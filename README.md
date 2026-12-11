# VeriClaim Hackathon

VeriClaim est un prototype de tri et d'arbitrage de sinistres d'assurance. Le systeme recoit un dossier de sinistre automobile et produit une decision traceable, un score de risque de fraude et un projet de lettre.

Ce depot est le kit de depart des equipes. Il contient le sujet, le perimetre recommande, les contrats d'echange, un dossier de demonstration et la grille d'evaluation.

## Demarrage rapide

1. Lire [BRIEF.md](BRIEF.md), puis choisir un niveau d'ambition.
2. Prendre connaissance du contrat [contracts/evidence-store.schema.json](contracts/evidence-store.schema.json).
3. Executer la chaine sur [data/sample-claim](data/sample-claim/).
4. Mesurer le resultat avec [EVALUATION.md](EVALUATION.md).
5. Pour noter les equipes, suivre [EVALUATOR_GUIDE.md](EVALUATOR_GUIDE.md).
6. Completer [SUBMISSION.md](SUBMISSION.md) avant la soutenance.
7. Pour le workflow des branches et les acces directs, suivre [COLLABORATION.md](COLLABORATION.md).
8. Pour les resultats et metriques a fournir, suivre [RESULTS_EXPECTATIONS.md](RESULTS_EXPECTATIONS.md).

## Travail demande aux equipes

Construire un prototype qui transforme un dossier de sinistre automobile en decision exploitable et verifiable.

Le prototype doit au minimum :

- recevoir et valider un dossier de sinistre ;
- analyser au moins deux modalites, par exemple formulaire + image ou formulaire + document ;
- produire des conclusions structurees dans l'EvidenceStore ;
- rechercher les clauses pertinentes du contrat et citer les preuves utilisees ;
- calculer un score de risque de fraude avec des signaux explicables ;
- prendre une decision ou orienter le dossier vers une revue humaine ;
- gerer au moins un fichier manquant, une information contradictoire ou une sortie invalide ;
- fournir une demonstration, des tests et des mesures ;
- documenter les choix techniques, les limites, la latence et le cout estime.

Les equipes peuvent choisir le niveau de base, intermediaire ou avance decrit dans [BRIEF.md](BRIEF.md). Elles doivent privilegier une chaine complete et mesuree plutot qu'une couverture superficielle de toutes les modalites.

## Dataset principal recommande

Le projet recommande **VehiDE** pour l'analyse des dommages automobiles. Il contient environ 13 945 photos haute resolution et plus de 32 000 instances annotees. La page du dataset indique une licence Apache 2.0. Les instructions de telechargement reproductibles sont dans [data/vehide/README.md](data/vehide/README.md).

Les images ne sont pas incluses dans GitHub en raison de leur taille ; chaque equipe les telecharge localement.

Le pack de cas synthetiques inclut aussi des declarations, polices, clauses de contrat et resultats attendus pour tester le flux complet : [data/synthetic-dataset/README.md](data/synthetic-dataset/README.md).

## Infrastructure VeriClaim

### Portails client et agent

L’interface Next.js, TypeScript et Tailwind est disponible sur
http://127.0.0.1:3000 après `docker compose up --build -d`.
L’espace client permet de déposer un formulaire et des pièces, puis de
suivre le dossier avec la référence retournée. L’espace agent
(`/agent`) affiche la file, permet de télécharger les pièces et d’enregistrer
une décision motivée. La décision est consultable dans le suivi client.

Le backend réutilise l’ingestion et stocke les dossiers et pièces dans
`portal.sqlite3` sur le volume d’uploads. Le dépôt passe en revue manuelle.
Le traitement automatique des dépôts dépend du raccordement des agents
d’extraction à l’EvidenceStore. Le portail est destiné aux données
synthétiques sur l’interface locale de la machine et fonctionne sans comptes
ni clé LLM. Streamlit reste la page de statut de l’infrastructure sur le port 8501.

Cette infrastructure fournit le socle du workflow. Le backend expose aussi
`POST /claims/contract-reasoning` pour évaluer la couverture du contrat synthétique
à partir de preuves déjà extraites. Le format des preuves et des citations est
décrit dans [ARCHITECTURE.md](ARCHITECTURE.md#raisonnement-contractuel).

### Architecture

```mermaid
flowchart LR
    Browser[Browser] -->|HTTP :3000| Web[Next.js client and agent portals]
    Browser[Browser] -->|HTTP :8501| Frontend[Streamlit frontend]
    Web -->|HTTP backend:8000| Backend[FastAPI backend]
    Frontend -->|HTTP backend:8000| Backend[FastAPI backend]
    Backend -->|HTTP vision-service:8001| Vision[FastAPI vision service]
    Backend -->|read-only| Data[(data and contracts)]
    Backend -->|read/write| Results[(results)]
    Backend -->|read/write| Uploads[(named uploads volume)]
    Vision -->|read-only| Models[(vision-service/models)]
```

The containers share the `vericlaim-network` bridge network. The Next.js portal and Streamlit call the backend over HTTP. The backend checks the vision service, which can start without model weights.

### Project structure

```text
backend/                 FastAPI API, settings, logging and vision HTTP client
  app/api/               Health, claim processing and portal routes
  app/clients/           Outbound service clients
  tests/                 Backend unit and integration tests
vision-service/          FastAPI model availability service
  app/api/               Health routes
  app/inference/         Future inference integration
  models/                Optional local model weights (not committed)
  tests/                 Vision service tests
frontend/                Streamlit status page and backend API client
web/                     Next.js client and agent portals
contracts/               Existing AXA JSON contracts (read-only in Docker)
data/                    Existing synthetic claims and optional local datasets
results/                 Writable output directory
docker-compose.yml       Local infrastructure and web portals
```

### Service responsibilities

| Service | Responsibility | Host URL |
| --- | --- | --- |
| `backend` | Claim processing, portal data and service health | http://127.0.0.1:8000 |
| `vision-service` | Health and model file availability | http://localhost:8001 |
| `frontend` | Infrastructure status UI | http://localhost:8501 |
| `web` | Claim submission, tracking and agent review | http://127.0.0.1:3000 |

The backend exposes `GET /`, `GET /health`, `GET /health/vision`, and Swagger documentation at `/docs`. The vision service exposes `GET /`, `GET /health`, and `/docs`. The frontend retrieves status through backend HTTP requests and reports outages without stopping the page.

### Prerequisites

- Docker Desktop with Docker Compose v2, running on Windows.
- Git for source control.
- Python 3.11 for running the services or tests outside Docker.

### Environment configuration

Compose uses safe defaults and does not require a `.env` file. To customize ports or settings in PowerShell, copy the example and edit `.env`:

```powershell
Copy-Item .env.example .env
```

The key settings are `BACKEND_PORT` (8000), `VISION_PORT` (8001), `FRONTEND_PORT` (8501), `WEB_PORT` (3000), `VISION_SERVICE_URL` (`http://vision-service:8001`), `BACKEND_URL` (`http://backend:8000`), `MODEL_PATH` (`/app/models/best.pt`) and `HTTP_TIMEOUT` (10 seconds). Leave secrets out of Git. No external API keys are required to start the infrastructure.

### Start and stop with Docker Compose

Run from this repository directory:

```powershell
docker compose up --build
```

Wait for health checks and inspect service state:

```powershell
docker compose up --build -d --wait
docker compose ps
```

Use the host URLs listed above. Check health in PowerShell:

```powershell
Invoke-RestMethod http://localhost:8000/health
Invoke-RestMethod http://localhost:8000/health/vision
Invoke-RestMethod http://localhost:8001/health
```

Open the API documentation at http://localhost:8000/docs and http://localhost:8001/docs. The Streamlit page is at http://localhost:8501.

Stop containers and the Compose network:

```powershell
docker compose down
```

Uploaded documents remain in the named `vericlaim-uploads` volume. Results are written to the local `results/` directory. Input `data/`, `contracts/`, and model files are mounted read-only. `docker compose down -v` removes named volumes and their contents.

### Run services individually

In separate PowerShell terminals, install each service's dependencies and launch Uvicorn or Streamlit:

```powershell
Push-Location backend
python -m pip install -r requirements.txt
$env:VISION_SERVICE_URL = "http://127.0.0.1:8001"
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
Pop-Location
```

```powershell
Push-Location vision-service
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8001
Pop-Location
```

```powershell
Push-Location frontend
python -m pip install -r requirements.txt
$env:BACKEND_URL = "http://127.0.0.1:8000"
python -m streamlit run app.py --server.address=0.0.0.0 --server.port=8501
Pop-Location
```

### Tests and validation

Install development dependencies and run each service's tests from its directory:

```powershell
Push-Location backend
python -m pip install -r requirements-dev.txt
python -m pytest tests
Pop-Location

Push-Location vision-service
python -m pip install -r requirements-dev.txt
python -m pytest tests
Pop-Location

Push-Location frontend
python -m pip install -r requirements-dev.txt
python -m pytest tests
Pop-Location
```

Validate Compose configuration and container health with:

```powershell
docker compose config --quiet
docker compose up --build -d --wait
docker compose ps
```

### Troubleshooting

- If Docker reports a pipe or daemon connection error on Windows, start Docker Desktop and confirm the current user can access its engine.
- If a host port is occupied, set `BACKEND_PORT`, `VISION_PORT`, or `FRONTEND_PORT` in `.env` and restart Compose.
- If `/health/vision` reports `degraded`, inspect `docker compose logs vision-service`; backend health remains independent.
- `model_available: false` is expected until `vision-service/models/best.pt` is supplied locally. Model weights are not downloaded by this project.
- Inspect logs with `docker compose logs --follow backend vision-service frontend`.



## Principes non negociables

- Les donnees de demonstration sont synthetiques : ne jamais deposer de donnees personnelles reelles.
- L'arbitre ne lit que l'EvidenceStore, jamais les pieces brutes.
- Toute affirmation de decision doit citer un `evidence_id` existant.
- Une sortie invalide doit etre rejetee explicitement et rester observable.
- Les secrets restent dans un fichier `.env` local et ne sont jamais commites.

## Structure

```text
BRIEF.md                 Sujet et objectifs
ARCHITECTURE.md          Architecture cible et flux de demo
DATASETS.md              Donnees autorisees et regles de confidentialite
EVALUATION.md            Mesures et grille de notation
SUBMISSION.md            Checklist de rendu des equipes
EVALUATOR_GUIDE.md       Procedure de notation commune
contracts/               Contrats JSON de l'interface entre agents
data/sample-claim/       Dossier synthetique de demonstration
data/synthetic-dataset/  Cas, polices et contrat synthetiques
data/vehide/             Instructions pour le dataset image principal
```

## Services optionnels

Une implementation locale est acceptable. Les services suivants sont facultatifs : un fournisseur LLM, Supabase pour la persistance et Langfuse pour la tracabilite. Les equipes doivent documenter leurs choix et les limites de leur prototype.

## Licence des donnees

Chaque equipe doit verifier la licence des jeux de donnees externes utilises et l'indiquer dans sa presentation. Le dossier `data/sample-claim` est synthetique et fourni uniquement pour la demonstration.
