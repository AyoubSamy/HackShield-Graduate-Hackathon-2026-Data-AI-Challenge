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

## Gemini multimodal client

The reusable `backend.app.clients.gemini.GeminiClient` accepts a prompt, optional decoded text, and prepared JPEG, PNG, or PDF bytes. It uses the caller's Pydantic response model for JSON output and validates the returned JSON before returning. This checks response shape only; extraction agents remain responsible for factual and domain validation. Binary attachments are limited to 20 MiB combined per request.

The client omits JSON Schema's `additionalProperties` keyword from the schema sent to Gemini because the provider rejects it. The full caller-defined Pydantic model still validates the returned JSON, including rejecting extra fields when configured to do so.

## Attachment preparation

`backend.app.processing.attachment_preparation.prepare_attachment` accepts an already resolved and technically classified `PreparedAttachment`. It returns an in-memory `PreparedContent` that preserves the original source reference, source format, and source MIME type while separately identifying the prepared format and MIME type. JPEG, PNG, and PDF remain bounded byte content; TXT remains bounded UTF-8 text; SVG is rasterized to PNG for the classifier and can be reused by a future Vision Agent. No converted files are persisted, and the source technical classification is never rewritten.

CairoSVG 2.9.1 performs rasterization; `libcairo2` is installed in the backend image. The XML is first parsed with `defusedxml` and restricted to SVG root, title/description, rectangle, path, circle, and plain text elements with a small allowlist of presentation attributes. DTDs, entities, scripts, event handlers, resource references, stylesheets, embedded content, foreign namespaces, and unsupported SVG features are rejected before rendering. CairoSVG runs with its unsafe mode disabled. SVG input is capped at 256 KiB, structural depth at 32, elements at 1,000, output dimensions at 1,024 pixels per edge, total output at 1,048,576 pixels, and PNG bytes at 8 MiB.

Rasterization runs in a fresh `multiprocessing` worker created with the `spawn` context on Windows and Linux. The worker receives only sanitized SVG bytes, output dimensions, and a temporary output path; it receives no claim, application settings, or Gemini credentials. It writes the PNG to a temporary file and returns a small status over IPC, avoiding transfer of large image bytes through a pipe. The parent enforces a deadline from before process startup through result collection, terminates a worker that exceeds it, escalates to `kill` if needed, joins it with bounded cleanup waits, and removes the temporary file. The timeout error is `render_timeout`; failures do not produce prepared content or invoke Gemini. Configure `SVG_RENDER_TIMEOUT_SECONDS` (default 5 seconds, allowed range greater than 0 and at most 30 seconds).

This process boundary bounds rendering time and prevents a slow renderer from blocking the parent indefinitely after the worker starts. It is not a filesystem, network, or memory sandbox: the child has the service user's permissions. No hard memory limit or concurrent-render limit is implemented. Cleanup can extend return time by up to two short termination grace periods after the deadline. The `spawn` path is selected for both Windows and Linux. Linux Docker execution was verified; Windows execution could not be run in the current environment because its local Python 3.11.7 installation does not have the backend dependencies, including CairoSVG and its native Cairo runtime.

The allowlist covers the official AXA illustrations, not the full SVG standard. Unsupported legitimate SVG features must be rejected or explicitly added to the allowlist with security tests. Rasterization changes representation only; a vehicle illustration is not evidence of real damage. The demonstration claim and all four synthetic claims remain compatible: six SVG references rasterize to PNG and four TXT references remain text. The three unique official SVGs render at 1024×597. On the rebuilt Linux container, the six SVG references took 1.057–1.178 seconds each (1.104 seconds average) including process startup and output collection, compared with the earlier 35–73 ms in-process measurements. Process isolation adds roughly one second per SVG; it remains within the default five-second timeout for these files.

Configure `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_TIMEOUT_SECONDS`, and `GEMINI_MAX_RETRIES` in the backend environment. `.env` is ignored by Git; keep the key out of source, frontend, and vision-service configuration. The example model is `gemini-3.8-flash`, which Google currently documents as supporting image, PDF, and structured JSON input/output. Select another compatible model by setting `GEMINI_MODEL`.

```python
from app.clients.gemini import GeminiAttachment, GeminiClient

client = GeminiClient()
try:
    result = client.generate_structured(
        "Describe the supplied image as JSON.",
        ResponseModel,  # caller-defined Pydantic model
        attachments=[GeminiAttachment(image_bytes, "image/jpeg")],
    )
finally:
    client.close()
```

The request timeout is configured in seconds (30 by default, at most 120). The client disables SDK-level retries and makes at most one application retry after a short 0.25 second delay, only for transient failures. Client errors expose stable codes without provider response text or credentials. Live smoke tests are deliberately separate from the default test suite: set an authorized key, send only synthetic content, and call the client once; no live request is made automatically.

## AI attachment classification

The `AttachmentClassificationAgent` consumes one `PreparedAttachment` and asks the
existing `GeminiClient` to classify its actual prepared content. This semantic label is
separate from the ingestion classifier's technical format, MIME type, and category.
Supported labels are:

| Category | Meaning | Intended downstream route |
|---|---|---|
| `VEHICLE_PHOTO` | Vehicle photograph or illustration | Candidate for Vision Agent after a separate compatibility check |
| `REPAIR_ESTIMATE` | Proposed repair work or cost | Document Agent |
| `INVOICE` | Billing document requesting or recording payment | Document Agent |
| `INSURANCE_CONTRACT` | Insurance agreement or coverage terms | Document Agent |
| `ACCIDENT_REPORT` | Accident description or record | Document Agent |
| `OTHER` | Identifiable unrelated content | Relevance review |
| `UNKNOWN` | Ambiguous, unreadable, or insufficient content | Uncertainty review |

The model-reported confidence describes only its classification confidence; it is not
calibrated accuracy, evidence strength, fraud risk, or coverage probability. Successful
`UNKNOWN` and `OTHER` labels remain classifications. File preparation, configuration,
provider, and output-validation failures return explicit failed results with no category
or confidence. The source reference is copied from the trusted prepared attachment and is
never requested from Gemini.

JPEG, PNG, and PDF are sent as bounded bytes. TXT is decoded as UTF-8 (including an
optional BOM) and limited to 1 MiB. Binary content is limited to 20 MiB per attachment.
SVG content passes through the secure preparation profile above and is sent as PNG bytes.
The original SVG remains unchanged, and the technical classifier continues to report its
source format as SVG. Successful rasterization does not establish suitability for a
specialized damage model; that compatibility check remains downstream.

The classification prompt treats attachment content as untrusted, instructs the model to
ignore embedded directions, and limits it to the seven categories and a concise observable
reason. The prompt does not provide tools, paths, or other application configuration. This
does not establish resistance to real adversarial documents; downstream agents must still
validate facts and content. No low-confidence threshold is applied.

Routing remains a future deterministic orchestration responsibility. `VEHICLE_PHOTO` is
only a candidate for Vision, and `REPAIR_ESTIMATE`, `INVOICE`, `INSURANCE_CONTRACT`, and
`ACCIDENT_REPORT` are candidates for Document. A label alone does not establish technical
compatibility or invoke either agent.

For an optional live smoke request, configure an authorized `GEMINI_API_KEY` and supported
`GEMINI_MODEL`, then use one synthetic attachment and a caller-defined Pydantic response
model with `GeminiClient.generate_structured`. Keep live requests outside the default test
suite; do not use real customer data or print credentials. Automated tests use mocked
Gemini responses.

On 2026-12-11, a separately approved three-request smoke test sent the three official
synthetic SVG illustrations through ingestion, isolated rasterization, this agent, and
`GeminiClient` using `gemini-3.5-flash` with retries disabled. All three returned
`VEHICLE_PHOTO` with model-reported confidence `0.95`. Rasterization took 1.049–1.166
seconds, GeminiClient calls 15.583–30.046 seconds, and full classification 16.685–31.095
seconds. This small smoke test does not measure classification accuracy or establish image
authenticity or actual damage. The third observed client-call latency exceeded the nominal
30-second timeout by about 46 ms; the SDK timeout is not a strict end-to-end wall-clock
deadline.

## Deterministic form evidence extraction

`extract_form_evidence(claim: Claim) -> list[Evidence]` accepts an already validated,
normalized Claim DTO. It emits `form` evidence for the declared incident date, nonblank
incident type, description and location, estimated amount, policy identifier, and present
declaration metadata (`declared_at`, `reported_by`). The demo DTO's nonblank policy
`coverage` and numeric `deductible_eur` are also preserved as form declarations; they are
not contract evidence or a coverage decision. Missing optional values produce no evidence.
Claim IDs, the default `domain`, and attachment paths are not extracted.

Evidence IDs use the stable `ev-form-<field>` convention. Source references use
`claim:<claim_id>#/<canonical Claim DTO path>`; these identify normalized fields and do
not claim to be pointers into the original JSON, whose demo and synthetic shapes differ.
Ordering follows the declared incident fields, amount, policy ID, metadata, then embedded
policy declarations. Confidence is `1.0` for deterministic extraction fidelity from a
validated DTO only; it says nothing about truth, damage accuracy, coverage, or fraud.
Statements consistently describe what the claimant or form declares. The extractor does
not inspect attachments, access files or networks, invoke Gemini, or make business
decisions. Its returned `Evidence` instances are validated by the existing Pydantic DTO.
Verification on 2026-12-11 ingested the demonstration claim and all four synthetic claims
successfully and produced 8, 6, 6, 6, and 6 evidence items respectively. Extraction-only
latencies measured 0.323, 0.190, 0.101, 0.259, and 0.101 ms. The full backend suite passed
426 tests (one pre-existing Starlette deprecation warning) against a 416-test baseline.
