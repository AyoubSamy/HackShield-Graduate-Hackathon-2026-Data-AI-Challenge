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

## Evidence item contract

`backend.app.schemas.evidence.Evidence` represents one factual statement from one source. Extraction agents will create these items with an official source type, preserve a source reference for traceability, and use `attributes` for structured JSON facts. `confidence` describes confidence in extracting or observing that statement; it does not represent honesty, fraud, coverage, or decision correctness. An Evidence item is not the complete EvidenceStore: collection, fraud, and consistency results remain separate contracts and are not modeled here.
