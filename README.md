# TraceWave

> Evidence-led telecom analytics: a streaming C11 call-event library, reproducible reports, an interactive local dashboard, optional Gemini commentary, and a read-only DevSecOps scanner.

TraceWave is a personal, local-first network analytics project. It explores a CaDENCE call-disconnection dataset and turns records into descriptive metrics and investigation leads. It does not connect to carrier infrastructure, confirm incidents, or make network changes.

## What is inside

| Component | Role |
| --- | --- |
| **C11 analysis library** | Aggregates counts by drop label, RAT code, handover flag, and RSRP/RSRQ bands; tracks signal sums and counts for means. |
| **Python Parquet adapter** | Reads date-partitioned data in PyArrow batches and passes normalized events to C. |
| **Deterministic report generator** | Calculates group comparisons and daily metrics, then applies Tukey 1.5xIQR outlier checks. |
| **Gemini integration (optional)** | Writes evidence-linked narrative commentary from aggregate metrics, never raw Parquet rows. |
| **DevSecOps review agent** | Applies local read-only starter rules to source and configuration. |
| **TraceWave web app** | Displays the dashboard, saved reports, task progress, and print-friendly views on this computer. |

## How the pipeline works

```mermaid
flowchart LR
    A[CaDENCE Parquet partitions] --> B[Python adapter reads batches]
    B --> C[C11 analysis library]
    C --> D[Aggregate summary JSON]
    A --> E[Daily partition metrics]
    D --> F[Deterministic analytics report]
    E --> F
    D --> G{Gemini enabled?}
    E --> G
    G -->|Aggregate evidence only| H[Gemini commentary]
    I[Project source and config] --> J[Local read-only security rules]
    J --> K[Security findings JSON]
    D --> L[Local web dashboard and reports]
    F --> L
    H --> L
    K --> L
```

1. The adapter reads Parquet partitions in batches, maps CaDENCE fields to the C API, and accumulates a summary without loading the full dataset into memory.
2. Python scans each daily partition and combines daily measures with the C summary to write deterministic analytics and an outlier scan.
3. If enabled, the AI client sends aggregate counts, means, shares, and anomaly summaries to Gemini. It validates the structured response and marks root cause as unconfirmed.
4. The DevSecOps agent scans project files for a limited set of risky patterns. It does not edit files or apply fixes.
5. The web app reads saved artifacts from `outputs/`.

**Retry behavior:** Gemini gets one request with a 180-second timeout; there is no automatic retry. If it fails, the `-WithAI` runner stops at that stage. A manual rerun starts from the beginning and rereads the dataset. The local-only pipeline can generate deterministic reports and a security scan without Gemini.

## Dashboard guide

- **Overview** - saved dataset totals, drop-labelled share, partition count, latest report, and task activity.
- **Dataset dashboard** - standalone HTML charts with grouping and measure controls. The full pipeline does not regenerate this saved snapshot when a different dataset is selected.
- **Reports** - analytics, optional Gemini commentary, and security findings. Use **Print / Save PDF** and choose Save as PDF in the browser dialog.
- **Security scan** - read-only local results. A potential issue is a rule match for a developer to inspect, not a confirmed vulnerability. Zero matches is not a full audit.
- **How it works** - in-app guide to the screens, processing stages, Gemini evidence, and retries.
- **Run analysis** - reprocesses the selected dataset and writes updated outputs. Processing the current 98 partitions takes several minutes.

The overview and report viewer load saved files; simply opening the app does not run analysis. Task activity shows background pipeline logs and status.

## Dataset and interpretation

Included sample outputs describe CaDENCE release v1.4 for 2024-03-09 through 2024-06-14: 98 daily Parquet files and 125,532,358 records. The dataset is **not included** in this repository. Obtain it separately under its source terms, then select its folder in the app or pass it to the runner. The original local copy was approximately 512 MB.

This release is enriched for dropped-call records. Its 17.45% drop-labelled share describes this sample, not a live network drop rate. Differences by radio metrics, handovers, and disconnect RAT are associations, not proof of cause. The dataset lacks independent cell-level counters, topology, maintenance records, and ground-truth incident timelines.

## Quick start on Windows

### Prerequisites

- Windows 10 or later
- Python 3.10 or later
- CMake 3.16 or later, a C11 compiler, and Ninja (MSYS2 UCRT64 with GCC/Ninja is the tested build path; MSVC can be used with a matching library path)
- The CaDENCE Parquet folder, downloaded separately

Install Python dependencies from PowerShell in the project root:

```powershell
python -m pip install -r ./c-call-analysis/python/requirements.txt
```

### Build the C library

In an MSYS2 UCRT64 shell opened at the project root:

```bash
cmake -S c-call-analysis -B c-call-analysis/build-ucrt64 -G Ninja -DCMAKE_C_COMPILER=gcc
cmake --build c-call-analysis/build-ucrt64
```

The runner expects `c-call-analysis/build-ucrt64/libcall_analysis.dll` by default. If you build elsewhere, pass the DLL path with `-LibraryPath`.

### Run the analysis

Replace the sample path with your dataset folder:

```powershell
& ./run_project.ps1 -DatasetPath "C:/Data/CaDENCE/data_by_date"
```

To add Gemini commentary after configuring a key, include `-WithAI`:

```powershell
& ./run_project.ps1 -DatasetPath "C:/Data/CaDENCE/data_by_date" -WithAI
```

When an AI-enabled run fails during Gemini, the runner stops before its final security scan. Run the scanner separately to complete that stage.

### Open the web app

Double-click `Start TraceWave.bat`, or run `python -u ./webapp/server.py` from the project root. Keep the server window open. Open `http://127.0.0.1:8765/` in a browser running on the same Windows computer. The server binds to loopback only; embedded or remote browsers may not share your computer local host.

## Gemini setup and data sent

Copy `.env.example` to `.env` in the project root and add your key:

```text
GEMINI_API_KEY=your_key_here
```

`.env` is ignored by Git. Never commit it or paste the key into source code. The default model is configured in `ai_tools/gemini_client.py`; `GEMINI_MODEL` can override it.

Analytics commentary sends aggregate counts, means, group shares, and anomaly summaries to Gemini - not individual calls or Parquet files. Optional security triage sends finding IDs, severity, rule titles, relative paths, and line numbers, not source lines. The local-only scan makes no AI request.

## Run the security scan by itself

```powershell
python ./devsecops-agent/agent.py --repo . --output ./outputs/devsecops-findings.json
```

Optional Gemini triage:

```powershell
python ./devsecops-agent/agent.py --repo . --ai-triage --output ./outputs/devsecops-findings.json
```

The built-in rules are a starter review, not a replacement for maintained tools such as Gitleaks, Semgrep, Bandit, pip-audit, or Trivy. No external scanner is bundled or installed.

## Output files

| File | Contents |
| --- | --- |
| `outputs/cadence-c-summary.json` | C-library aggregate summary. |
| `outputs/cadence-daily-metrics.csv` | Daily record counts and drop-labelled shares. |
| `outputs/cadence-analytics-report.md` | Deterministic report and 1.5xIQR daily checks. |
| `outputs/cadence-gemini-report.md` | Optional AI narrative; its timestamp may be older if a later request timed out. |
| `outputs/cadence-gemini-analysis.json` | Structured Gemini response used by the report. |
| `outputs/cadence-dataset-dashboard.html` | Saved interactive dashboard snapshot. |
| `outputs/devsecops-findings.json` | Local security scan findings and metadata. |
| `outputs/CaDENCE Dataset Profile.md` | Dataset inventory and descriptive profile. |
| `outputs/Project Foundation.md` | Goals, scope, and project foundation notes. |

The reports and data files in `outputs/` are sample artifacts. Their timestamps may differ; regenerate them against your own dataset before treating them as a single fresh run.

## Project layout

```text
TraceWave/
├── ai_tools/                  # Gemini client and report generation
├── c-call-analysis/           # C11 library, Python adapter, report generator
├── devsecops-agent/           # Read-only local security review agent
├── outputs/                   # Sample summaries, reports, metrics, dashboard
├── webapp/
│   ├── server.py              # Loopback-only server and task API
│   └── static/index.html      # TraceWave interface
├── run_project.ps1            # Full analysis pipeline
├── Start TraceWave.bat        # Windows web-app launcher
├── .env.example               # Safe Gemini-key template
└── README.md
```

## Scope and license

TraceWave is an educational analysis prototype. It does not provide operational monitoring, confirmed causal root-cause analysis, a complete security audit, or autonomous remediation. No open-source license is included; all rights remain with the copyright holder by default.

See [`c-call-analysis/README.md`](c-call-analysis/README.md) and [`devsecops-agent/README.md`](devsecops-agent/README.md) for component details.

