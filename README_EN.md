# RxGuard v1.0 — Synthetic Prescription Case Library

RxGuard is a local educational Streamlit prototype. It combines the earlier mapping-candidate review features with a library of synthetic cases that compares the existing evaluator's output with each scenario's expected result.

> **Important:** RxGuard must not be used to process real prescriptions or decide whether to dispense them. It is not presented as a medical device, certified system, or tool that establishes legal compliance. Its rules remain under review. The app does not authenticate reviewers or approve mappings. Do not enter patient data or real prescription content.

## Screenshots

The images below show the application UI. Product data shown in DEMO mode is fictional.

### Project overview

![RxGuard dashboard](docs/screenshots/przegl%C4%85d%20projektu.png)

### Synthetic case library

![Synthetic case library](docs/screenshots/biblioteka%20przypadkow.png)

### Product catalog and mappings

![Product catalog and mappings](docs/screenshots/produkty%20i%20mapowania.png)

### Demo laboratory

![Demo laboratory](docs/screenshots/laboratorium%20demonstracyjne.png)

### Integrity audit

![Integrity audit](docs/screenshots/audyt.png)


## Version 1.0 features

- 11 synthetic scenarios in a case library, linked to rule identifiers and a registry version.
- Case-library schema and input validation, with individual-case and full-suite execution.
- Mapping-candidate review queue, recommendation history, evidence manager, audit dashboard, and exports.
- Product catalog based on a local RPL snapshot, supporting substance mapping, and data-quality views.
- Automatic DEMO mode with at least five fictional products when the local RPL snapshot is unavailable.
- Local event journal with SHA-256 chain and head-checkpoint verification.

A case result only indicates whether the current code returned the status expected by a synthetic scenario. It does not validate legal interpretation or the correctness of a prescription.

## Run locally

Python 3.10 or newer is required. Internet access is needed on first setup to install Python packages.

### Windows

1. Download or clone the repository and extract the complete folder.
2. Run `start_rxguard.bat`. It creates a local `.venv`, installs dependencies, and starts the app.

### Windows, macOS, or Linux — manual setup

From the project directory, create and activate a virtual environment, then install dependencies:

    python -m venv .venv
    # Windows PowerShell:
    .venv\Scripts\Activate.ps1
    # macOS / Linux:
    source .venv/bin/activate
    python -m pip install -r requirements.txt

Start the app:

    python -m streamlit run app.py

Streamlit prints a local address and opens the app in a browser. Do not expose it publicly as a clinical system.

## Product catalog: DEMO or local RPL

- If `data/rpl_human_products.json` exists locally, the app uses that full snapshot.
- If it is absent, the app automatically loads `data/demo_products.json`. A visible **DEMO MODE** notice explains that all products are fictional and are not from the RPL.
- `.gitignore` excludes `data/rpl_human_products.json`. To use the full catalog locally, place it at that path. Refresh the app after adding or removing the file.
- Redistribution terms for the supplied RPL snapshot have not been confirmed. Do not add it to a public GitHub repository until you have checked your rights.

## Tests

`requirements.txt` also installs pytest. Run the full suite from the project directory:

    python -m pytest -q

See [TESTING.md](TESTING.md) for test coverage and limitations.

## Data and privacy

- `data/test_cases.json` contains scenarios marked as synthetic. Do not add real data to the library.
- `data/demo_products.json` contains at least five completely fictional demo records.
- If available locally, `data/rpl_human_products.json` is a product-catalog snapshot dated 2026-11-27, prepared from a file supplied to the project. Its source metadata describes 20,395 human-product records. It is a local file, not a live URPL connection.
- Redistribution terms for this specific RPL snapshot have not been confirmed. Check the source terms and redistribution rights before adding the file to a public repository. [Dataset entry on the Open Data Portal](https://dane.gov.pl/pl/dataset/397/resource/65521,wykaz-produktow-leczniczych-plik-w-formacie-xlsx).
- Reviews and sources are stored locally in `data/mapping_review_events.jsonl`. The journal may contain manually entered reviewer codes and rationale text. `.gitignore` excludes it; check `git status` before publishing.
- The journal and its head checkpoint are local files ignored by Git. Both being absent in a fresh clone means an empty journal; if only one is missing, the app reports an integrity problem. Deleting both after recording history cannot be detected without an external checkpoint copy.
- A pattern-based scan found no passwords, tokens, or patient-data fields in the prepared copy. Automated scanning does not replace manual review of changes and Git history.

## Prototype limitations

- Legal rules have limited scope and an `in_review` status. They require independent expert review before any professional use.
- There is no authentication, reviewer-qualification verification, or access control.
- Recommendations record opinions. They do not change mapping status, approve mappings, or activate rules.
- The journal and snapshots are local files. Hash-chain checks can detect inconsistencies, but without an external signed trust anchor they do not guarantee resistance to deliberate tampering.
- The app has no production deployment architecture, backups, multi-user store, or monitoring.
- No `LICENSE` file has been selected, so the repository does not yet have an open-source license. Choose one only after deciding the rights for the code and data.

## Project layout

- `app.py` — Streamlit configuration and navigation.
- `rxguard/` — domain logic, validation, analytics, exports, and UI modules.
- `data/` — JSON registries, candidates, catalog data, case library, and local journal.
- `tests/` — automated unit and validation tests.
- `ARCHITECTURE.md` — module boundaries and data flows.
- `TESTING.md` — test scope and instructions.
- `PUBLICATION_CHECKLIST.md` — pre-publication checklist (Polish).
- `.github/workflows/tests.yml` — runs pytest on every push and pull request.
