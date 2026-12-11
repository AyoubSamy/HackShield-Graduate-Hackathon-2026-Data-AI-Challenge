# Architecture de reference

```text
Dossier entrant
    |
    v
Validation -> Classification -> Orchestrateur deterministe
                                |        |        |
                                v        v        v
                         Image agent  PDF agent  Form/audio agent
                                \        |        /
                                 v       v       v
                              EvidenceStore
                                  |
                 +----------------+----------------+
                 v                                 v
          Raisonneur contrat                 Agregateur fraude
                 |                                 |
                 +----------------+----------------+
                                  v
                         Auditeur de coherence
                                  |
                         Arbitre aveugle
                                  |
                    Decision ou revue humaine
                                  |
                         Lettre de sortie
```

## Regle d'architecture

Le coordinateur est du code. Il determine les etapes, les retries et les etats d'erreur. Un modele de langage ne doit pas decider dynamiquement quelles etapes de controle sont necessaires.

## Frontiere EvidenceStore

Les specialistes lisent les pieces qui correspondent a leur role et ecrivent des preuves structurees. L'arbitre recoit uniquement le contenu valide de l'EvidenceStore. Le test minimal consiste a executer l'arbitre avec les pieces brutes indisponibles.

## Etats d'erreur minimaux

- `invalid_input` : dossier incomplet ou type de fichier non supporte ;
- `low_quality` : image, audio ou document inutilisable ;
- `extraction_failed` : extraction partielle ou en echec ;
- `citation_invalid` : preuve citee absente de l'EvidenceStore ;
- `needs_human_review` : ambiguite, risque eleve ou confiance insuffisante.

## Technologies possibles

Python, Pydantic, FastAPI, pytest, Next.js et TypeScript sont recommandes mais non obligatoires. LiteLLM, Transformers, Supabase et Langfuse sont des options. Une solution sans cloud est recevable si elle est reproductible.

## Unified claim ingestion

`backend.app.ingestion.pipeline.ingest_claim(raw_claim, base_dir, allowed_root)` accepts one raw claim dictionary and returns an `IngestionResult`. The caller must provide trusted filesystem roots; claim fields never select those roots. Use `load_claim` or `load_claims` when reading dataset JSON files.

The pipeline normalizes the source shape, validates it with the `Claim` DTO, then resolves and technically classifies each declared attachment. The loader reads JSON, the normalizer maps supported input shapes, the resolver enforces filesystem containment, and the classifier checks supported file formats. Prepared attachments preserve the source reference and declared modality alongside their resolved path and `FileClassification`.

`success` means the claim is valid and all attachments (including an empty list) were prepared. `partial` means the claim is valid but at least one attachment failed; successful attachments and individual errors remain available. `failed` means normalization or claim validation failed, so no attachment is processed. These statuses describe ingestion only, not evidence sufficiency, policy eligibility, fraud, or a claim decision. Attachment errors have stable codes and stages; absolute filesystem references are omitted from error source references.

The declared `image` modality is compatible with technical image files, while declared `pdf` is compatible with technical document files. This preserves the dataset convention where a `.txt` repair estimate is declared as `pdf`. Compatibility is technical and does not determine semantic relevance. The future attachment classification agent can use the prepared reference, format, MIME type, category, and resolved path to route the file to the Document or Vision Agent; those agents and their analysis are outside ingestion.

```python
from pathlib import Path

from app.ingestion.loader import load_claim
from app.ingestion.pipeline import ingest_claim

claim_path = Path("data/sample-claim/claim.json")
raw_claim = load_claim(claim_path)
result = ingest_claim(
    raw_claim=raw_claim,
    base_dir=claim_path.parent,
    allowed_root=Path("data").resolve(),  # trusted application configuration
)
```

## Raisonnement contractuel

`POST /claims/contract-reasoning` traite la partie contractuelle d’un dossier auto. Le corps
contient `claim_id`, `domain` et `evidences` au format EvidenceStore. Le même service est
appelable avec `ContractReasoner.from_dataset(...).reason(...)`. Les preuves sont attendues
après extraction, avant le calcul de `fraud` et `consistency`.

| Source | Attributs utilisés |
| --- | --- |
| `form` | `policy_id`, `incident_type`, `incident_date`, `incident_description`, `damage_side`, `collision_reported` |
| `pdf` | `amount_eur` du devis et `estimate_date` |
| `image` | `damage_side` observé si un dommage a été identifié |

Les dates sont au format ISO. Les montants sont numériques en euros. Les zones acceptées
sont `front`, `rear`, `left`, `right` et `lateral`. Une zone latérale déclarée est compatible
avec un dommage observé à gauche ou à droite. Le type `mechanical_failure` avec
`collision_reported: false` permet d’appliquer l’exclusion synthétique. Les montants
déclarés dans le formulaire et les montants extraits du devis conservent leur provenance.
Si la date et le montant du devis sont extraits dans des observations séparées, leur
`source_ref` doit désigner le même fichier avant l’ancre `#`.

Le contrat Markdown est découpé par clause. La recherche combine le classement lexical
BM25 et la similarité cosinus de vecteurs de concepts bilingues du domaine automobile.
Un reclassement tient compte des titres de clauses. Ces vecteurs locaux s’appuient sur
un vocabulaire limité au corpus synthétique. Le calcul contractuel fonctionne sans clé API.

Les règles métier du prototype associent chaque condition de couverture à un
identifiant de clause synthétique. Le Markdown fournit le texte indexé et cité.
Le raisonneur vérifie que la recherche a retrouvé la clause attendue et que les
identifiants des preuves utilisées existent dans le dossier. Une citation requise
introuvable entraîne une abstention avec le motif `citation_invalid`. Le code
évalue les dates, la garantie, la cohérence du dommage et la franchise à partir
de la police et des attributs extraits.

Le résultat contractuel fournit une couverture proposée, le motif, les citations et le
montant éligible lorsqu’il est calculable. Le montant est sérialisé en chaîne décimale
pour conserver la précision. La police synthétique et le contrat sont chargés depuis
`DATA_DIR/synthetic-dataset`. Le score de fraude, l’audit et la décision finale sont
produits par les étapes suivantes du workflow.

### Explication avec Groq

Renseigner `GROQ_API_KEY` dans le fichier `.env` à la racine et lancer ou relancer
le backend. Avec Docker Compose, utiliser `docker compose up -d --build backend`.
Le modèle configuré par défaut est `openai/gpt-oss-20b`.

Pour un résultat accompagné de citations, le backend transmet à Groq la conclusion
calculée, les clauses citées et les observations synthétiques associées. Groq rédige
une explication et restitue ses références en JSON structuré. Le backend accepte
cette explication si ses références correspondent à celles du résultat local.
Le statut de couverture et le montant restent calculés en Python. La réponse expose
`explanation_source`, qui vaut `groq` si la génération a été acceptée et `local`
si la clé est vide, si le service échoue ou si la validation rejette la génération.

## Agrégateur de fraude

`POST /claims/fraud-analysis` reçoit les mêmes observations structurées que le
raisonneur contractuel. Il compare les dates `incident_date` et `estimate_date`,
puis `estimated_amount_eur` (formulaire) et `amount_eur` (devis). Les signaux
incluent les identifiants des preuves comparées. Les deux règles s’appliquent
au scénario collision du jeu synthétique.

Le score du prototype ajoute 0,45 lorsque le devis précède le sinistre et 0,35
lorsque l’écart dépasse 30 % du plus grand des deux montants. Le seuil de revue
est fixé à 0,70 pour ces cas de démonstration. Une comparaison non évaluable
est listée dans `unavailable_checks`. Si les signaux disponibles ne suffisent
pas à atteindre le seuil et qu’une comparaison manque, le risque est `unknown`
et le score est `null`. Un signal ou un score élevé oriente le dossier vers
un examen, où les explications possibles sont vérifiées.

Avec Groq, l’agrégateur compare aussi le récit du formulaire et la zone observée
sur l’image lorsque les deux sont disponibles. Il conserve le signal faible
si la réponse cite les deux identifiants fournis. Ce signal est affiché à côté
du score. Le CSV d’entraînement ne fournit ni récits ni devis pour apprendre
à intégrer ces signaux au modèle.

Le script `scripts/train_fraud_model.py` entraîne une référence tabulaire distincte
sur `data/raw/fraud/fraud_oracle.csv`. Il utilise un découpage stratifié
entraînement/validation/test de 70/15/15. Dans la partie entraînement, une
validation croisée à trois plis compare le modèle initial à des variantes
de faible profondeur avec davantage de contexte sur la police, le véhicule
et l’accident. Les identifiants, les attributs démographiques et le champ
`Fault` sont exclus, ce dernier pouvant refléter une information établie
après la déclaration initiale. La précision moyenne (average precision) sert
à comparer les variantes, car les fraudes sont minoritaires. La sélection
retient la première variante dans l’ordre de complexité dont le score moyen
est à moins d’une erreur standard du meilleur score. Le seuil est
choisi en maximisant le F1 sur la partie validation. Le rapport compare ensuite
le modèle retenu et le modèle initial sur la même partie test. Il indique aussi
l’écart des scores de validation croisée entre apprentissage et validation.
Pour reproduire l’entraînement depuis la racine du dépôt :

```powershell
py -m pip install -r backend/requirements-fraud.txt
py scripts/train_fraud_model.py
```

Le modèle et son rapport sont écrits localement dans `results/fraud/`. L’API
utilise le score à règles tant que le pipeline de dossiers ne fournit pas les
variables tabulaires nécessaires au modèle entraîné.

## Audit de cohérence

`POST /claims/consistency-audit` reçoit trois objets liés au même `claim_id` :
`evidence_store` (dossier et observations en amont de l’audit),
`contract_reasoning` (sortie du raisonneur) et `fraud_analysis` (sortie de
l’agrégateur). La réponse contient `consistency.status` et `consistency.issues`,
compatibles avec le schéma EvidenceStore. `issue_details` fournit les codes et
les identifiants de preuve, et `requires_review` indique qu’un problème exige
un examen avant l’arbitrage.

Le code contrôle les références en amont et vérifie qu’un montant éligible est
étayé par le devis cité. Il reprend les contradictions traçables de l’agrégateur
et distingue une preuve indisponible d’une contradiction.

Quand Groq est configuré, il recoupe le récit du formulaire et les observations
des autres modalités, avec les résultats contractuels et de fraude en contexte.
Une vue sans dommage visible ne suffit pas à contredire un choc léger. Pour
contester une exclusion de panne mécanique, la preuve comparée doit rapporter
explicitement une collision. Un devis de carrosserie seul ne suffit pas.
Il renvoie des constats structurés et deux extraits textuels par constat. Le code
vérifie les identifiants, la provenance et la correspondance exacte des extraits
avec les preuves avant d’accepter la réponse. Les constats retenus conservent ces
extraits pour permettre la vérification. Le champ `llm_status` indique si
l’appel à Groq était désactivé, a été ignoré, a échoué ou si la réponse a été
rejetée ou acceptée. Les contrôles déterministes restent disponibles dans
tous les cas.

## Arbitre aveugle

`POST /claims/arbitration` accepte un seul EvidenceStore enrichi. En plus de
`claim_id`, `domain` et `evidences`, le dossier d’arbitrage porte
`contract_reasoning`, `fraud` (score, signaux et leurs références) et
`consistency` (statut, constats et indicateur de revue). En Python,
`ArbitrationEvidenceStore.from_steps(evidence, contract, fraud, audit)` assemble
les résultats des étapes et vérifie l’identifiant du dossier. Un risque
inconnu se représente par un score de fraude nul au sens JSON (`null`).

L’arbitre travaille à partir de ce seul objet. Il ne charge ni pièces, ni police,
ni contrat depuis le disque. Le LLM reçoit les observations citées, les extraits
contractuels déjà sélectionnés et les constats de l’audit, sans chemins des
pièces. Il propose une décision, une route, une justification et des citations
dans une sortie structurée.

Le backend vérifie que les références aux preuves existent et que les clauses
citées font partie des résultats contractuels valides. Le LLM doit respecter
le routage calculé et citer exactement les références autorisées. Une citation
ou un routage invalide déclenche une seconde tentative. Si aucune réponse n’est
acceptée après deux tentatives, la route est `human_review`. Sans clé LLM,
la proposition déterministe permet d’exécuter également la démonstration locale.
Une citation invalide reçue d’un agent en amont déclenche une revue humaine
directe. Les contraintes d’éligibilité et de routage sont évaluées en Python.

La réponse expose notamment `decision`, `route`, `fraud_score`,
`fraud_signals`, `eligible_amount_eur`, `citations`, `confidence` et
`needs_human_review`. Pour une route automatique, `confidence` est la plus
faible confiance des preuves citées. La valeur zéro accompagne une
abstention. Le seuil de confiance des preuves pour une route automatique
est fixé à 0,65 dans le prototype. `llm_status` indique le résultat de l’appel
au modèle.

## Rédacteur de sortie

`POST /claims/output-letter` reçoit la décision structurée renvoyée
par `POST /claims/arbitration`. Le service reçoit la référence du dossier, la
couverture proposée, la route, le montant éligible et les citations via cette
décision. Il ne consulte ni l’EvidenceStore ni les pièces.

La réponse est un projet de lettre en français avec un objet et un corps
(`status: draft`). Le backend compose le paragraphe qui décrit la proposition
de couverture, le montant éligible et les références contractuelles. Les routes
`human_review` et `fraud_review` produisent toutes deux un avis d’examen
complémentaire, sans indication du score ou des signaux internes de fraude.
Une décision incompatible avec sa route ou son montant est rejetée.

Lorsque le LLM est configuré, le service lui transmet uniquement le type de
lettre et lui demande une ouverture et une clôture. Le backend conserve le
paragraphe de décision. Si le texte produit contient, entre autres, un chiffre,
un montant ou une mention de paiement, le service redemande une formulation
une fois. Si la génération échoue ou reste invalide, il utilise des formules
locales. Le champ `llm_status` indique le résultat de la génération.
Le projet est retourné à l’appelant pour vérification avant tout envoi.
