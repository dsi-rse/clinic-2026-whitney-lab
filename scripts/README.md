# Scripts

Repo-wide runnable scripts. Each one uses `argparse` and is documented here. Scripts that belong to one experiment live in that experiment's folder instead.

| Script | What it does |
|---|---|
| `check_provenance.py` | Checks `provenance.json` records: the clinic checkout was clean (or acknowledged why not), each recorded commit is on GitHub in its own repository, each run names one OncoTrace commit and one contract digest, agrees with its own run record, ran an unmodified package, is reachable by the group, and was not served by more than one server start. With no paths it checks the records your branch adds or changes; `make check-provenance ARGS=experiments` audits everything. Run it before opening a PR. |

## `endometrial_data/`: build the report store from public data

These scripts rebuild the endometrial roster and report store from public TCGA
data on your own machine. Run them through `download.sh`, which runs them in
order and checks the result. See [docs/local-data.md](../docs/local-data.md).
They were copied from Mariam Hassan's repository (see
[docs/endometrial-data.md](../docs/endometrial-data.md)).

| Script | What it does |
|---|---|
| `download.sh` | Runs the five steps below and writes everything to `$DATA_DIR/endometrial/`. Safe to rerun. |
| `fetch_ucec_cohort.py` | Asks the GDC API which patients are in TCGA-UCEC and records the query and data release beside the answer. |
| `extract_ocr_pages.py` | Turns the public TCGA-Reports OCR archive into one text file per report page, for the endometrial patients only. |
| `build_ucec_sources.py` | Builds the roster (one patient barcode per row) and the page table the store is built from. |
| `build_ucec_document_store.py` | Joins each patient's pages into one report and writes the JSON Lines store that OncoTrace reads. |
| `verify_store.py` | Checks the local store against the shared copy: patient count, annotation quotes at their saved positions, and SHA-256. |

