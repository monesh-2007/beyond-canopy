# Ghost Population Intelligence

A biodiversity intelligence platform designed to detect possible wildlife population changes while correcting for sampling bias, survey effort, and imperfect species detection ($\psi$ vs. $p$).

> **Scientific Integrity Principle:** A non-detection is **never** automatically interpreted as species absence or extinction. Missing detector outputs (such as zero-effort or failed surveys) are kept strictly separate from genuine non-detections, and reference occupancy labels remain isolated from all modeling inputs.

---

## Project Structure

```text
ghost interlligence/
├── backend/
│   ├── __init__.py
│   ├── config.py             # Paths, canonical schemas, domains, and missing-token rules
│   ├── ingestion.py          # Read-only raw CSV ingestion with SHA-256 provenance
│   ├── validation.py         # Schema, duplicate, referential, and anomaly checks
│   ├── cleaning.py           # Non-destructive cleaning with raw preservation & flags
│   ├── integration.py        # Label-free site×wave and survey×species tables
│   ├── eda.py                # Descriptive summaries (no fabricated metrics)
│   ├── occupancy_prep.py     # Concept-separated views (psi, p, effort, detector, labels)
│   ├── reporting.py          # JSON and Markdown data-quality report generator
│   └── pipeline.py           # End-to-end Phase 1 CLI entrypoint
├── data/
│   ├── raw/                  # Expected raw CSV location (falls back read-only to datasets/)
│   ├── cleaned/              # Cleaned tables + isolated reference_occupancy_isolated.csv
│   │   └── model_ready/      # Label-free integrated tables for modeling
│   └── reports/              # data_quality_report.{md,json} & exploratory_summary.json
├── datasets/                 # Original untouched source CSV files (read-only)
├── frontend/                 # Reserved for future React + Vite + R3F + GSAP + Lenis 3D UI
├── tests/
│   └── test_pipeline.py      # Phase 1 invariant & leakage-prevention tests
├── requirements.txt
└── README.md
```

---

## Installation & Execution

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the Phase 1 Data Pipeline

From the project root (`d:\ghost interlligence`):

```bash
python -m backend.pipeline
```

This reads the original CSV files strictly read-only, validates schemas and anomalies, writes cleaned outputs to `data/cleaned/`, writes label-free integrated tables to `data/cleaned/model_ready/`, and generates reports in `data/reports/`.

### 3. Run Verification Tests

```bash
python -m tests.test_pipeline
```

---

## Phase 1 Outputs

- **Cleaned individual tables:** `data/cleaned/{sites_clean,species_clean,habitat_by_wave_clean,surveys_clean,detector_outputs_clean}.csv`
- **Isolated reference labels:** `data/cleaned/reference_occupancy_isolated.csv` (`allocation_split = UNKNOWN`)
- **Label-free integrated tables:** `data/cleaned/model_ready/{site_wave_habitat_table,observation_table}.csv`
- **Data-quality & EDA reports:**
  - `data/reports/data_quality_report.md`
  - `data/reports/data_quality_report.json`
  - `data/reports/exploratory_summary.json`

---

## Unresolved Data Issues & Missing Information

1. **Missing CAL / BLIND allocation:** `reference_occupancy.csv` covers 60 of the 120 sites, but no CAL/BLIND split metadata exists in the workspace. No split is assumed; `allocation_split` is marked `UNKNOWN` and labels are isolated.
2. **Source directory location:** Original CSVs reside in `datasets/` rather than `data/raw/`. Originals were left untouched and `backend/ingestion.py` falls back to `datasets/` read-only.
3. **Missing survey timestamps & coordinates:** Waves (`W0`–`W3`) lack calendar dates/seasonality, and `sites.csv` lacks latitude/longitude coordinates.
4. **Detector score anomalies:** `model_score` includes 263 percentage-formatted strings (converted to `[0, 1]`), 112 values of `-0.12`, and 88 values of `1.14` (preserved in `*_raw`, flagged, and set to `NaN` in cleaned numeric column).
5. **Survey duration anomalies:** 19 unique surveys have `active_minutes = -5` (set to `NaN`, raw preserved & flagged), 15 have `active_minutes > scheduled_minutes` (retained & flagged), and 443 have `active_minutes = 0` (all 4,430 corresponding detector rows have missing `reported_detection`, classified as `missing_zero_effort`).
6. **Audit budget constraint:** No verification budget limit has been provided yet for downstream site ranking.

---

## Deploy to Render

This repository includes a Render Blueprint and Dockerfile that build the React
frontend and serve it alongside the FastAPI backend in one web service. The UI
and `/api` endpoints share the same origin, and direct navigation to frontend
routes is supported.

1. Push `render.yaml`, `Dockerfile`, and the related source changes to the
   repository's `main` branch.
2. In Render, choose **New → Blueprint**, select `monesh-2007/beyond-canopy`,
   and deploy the `beyond-canopy` service.
3. Wait for the build and open the `.onrender.com` URL shown in the service
   dashboard.

The Blueprint uses Render's free web-service plan. Free instances may sleep,
and their local filesystem is ephemeral. The image includes the cleaned and
modeled outputs plus the frontend assets; it excludes source datasets and
isolated reference labels.

### Configure the sign-in account

The private dashboard and data API require one configured account; public
informational pages remain accessible. Generate the password hash locally from
the repository root. The password prompt does not echo the entered password:

```powershell
python -m backend.auth
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

In the Render service's **Environment** settings, set `AUTH_EMAIL` to your
login email, `AUTH_PASSWORD_HASH` to the first command's output, and
`AUTH_SECRET_KEY` to the second command's output. Keep these values private.
`AUTH_COOKIE_SECURE` is already set to `true` by the Blueprint. Save the
variables and redeploy; the home and analysis pages will then redirect to
`/login` until you sign in. Sessions expire after eight hours. On the free
plan, sessions may also be cleared when the instance restarts.
