# TraceWave

**Local telecom analytics workspace**

TraceWave turns call-disconnection records into reproducible summaries, daily metrics and readable reports. A local web interface brings the results together, with optional Gemini commentary to help explain patterns worth investigating.

![TraceWave overview showing dataset totals and the analytics report](docs/images/overview.png)

## Project video

[![Watch the updated TraceWave overview video](docs/images/video-cover.jpg)](docs/media/TraceWave-Overview-1080p.mp4)

[Watch or download the updated 1080p overview](docs/media/TraceWave-Overview-1080p.mp4) · [Subtitles](docs/media/TraceWave-Overview.srt)

[Earlier overview](https://github.com/user-attachments/assets/a0cac70e-230b-4a34-a996-845553f08ce2)

The video introduces the dataset, processing pipeline, new exploration views, and interpretation limits.

## Explore the workspace

### Overview

The overview displays the latest saved event totals, drop-labelled share and daily partition count. Start an analysis from the selected dataset folder and follow progress in Task activity.

### Dataset dashboard

Explore signal measurements and group comparisons using the chart controls. The dashboard is a saved HTML snapshot of the CaDENCE release.

![CaDENCE dashboard showing signal and group comparisons](docs/images/dataset-charts.png)

### Network health explorer

Filter the saved daily metrics by date. The trend and totals update for the selection. Choose **Inspect day** to open the corresponding local records.

![Network health explorer](docs/images/health.png)

### Call investigator

Select a local date-partitioned Parquet folder, then filter records by outcome, disconnect RAT code and handover. Each page scans at most 100,000 rows in file order. Use **Continue scanning** to examine later records. The displayed columns exclude subscriber identifiers.

![Call investigator](docs/images/investigate.png)

### Ask TraceWave

Ask about signals, handovers, RAT groups or daily trends. Local answers use saved aggregates. Optional Gemini answers send the question and aggregate summary to Gemini. Raw call rows are excluded. If Gemini fails, the app returns a local summary with a warning.

![Ask TraceWave](docs/images/ask.png)

### Report history

Save a snapshot of the current analytics and available commentary reports. Open a snapshot and use **Print / Save PDF** to export it. Snapshots are stored locally under `outputs/report-history`.

![Report history](docs/images/studio.png)

### Reports

Open the deterministic analytics report or optional Gemini commentary. Use **Print / Save PDF** to save the selected report from the browser.

![TraceWave reports view](docs/images/reports.png)

The app also includes a local review view and an in-app **How it works** guide.

## How the analysis works

```mermaid
flowchart LR
    A[CaDENCE Parquet files] --> B[Python batch adapter]
    B --> C[C11 analysis library]
    C --> D[Aggregate summary]
    A --> E[Daily metrics]
    D --> F[Analytics report]
    E --> F
    D --> G[Optional Gemini commentary]
    E --> G
    F --> H[Local web workspace]
    G --> H
    D --> H
```

1. Python reads the Parquet partitions in batches and maps event fields to the C library.
2. The library accumulates counts by outcome, radio access technology and handover, along with signal statistics.
3. Python calculates daily metrics and uses the Tukey 1.5 × IQR rule to flag unusual daily values.
4. The report generator writes the analytics report. If enabled, Gemini receives aggregate evidence and returns structured commentary.
5. The local web app displays saved outputs and task progress.

## What refreshes on a run?

| Output | Behavior |
| --- | --- |
| C summary, daily CSV, analytics report | Regenerated during a successful analysis run |
| Gemini report | Regenerated when enabled and the request succeeds |
| Dataset dashboard | Saved HTML snapshot, currently maintained separately |
| Dataset profile | Saved documentation |

Gemini requests have a 180-second timeout and no automatic retry. A failed request can leave older commentary in place. Running the full analysis again rereads the dataset.

## Quick start on Windows

### Requirements

- Python 3.10 or later
- CMake 3.16 or later, a C11 compiler and Ninja
- CaDENCE Parquet partitions downloaded separately
- A Gemini API key if you want AI commentary

### 1. Install Python dependencies

```powershell
python -m pip install -r ./c-call-analysis/python/requirements.txt
```

### 2. Build the C library

From an MSYS2 UCRT64 shell in the project root:

```bash
cmake -S c-call-analysis -B c-call-analysis/build-ucrt64 -G Ninja -DCMAKE_C_COMPILER=gcc
cmake --build c-call-analysis/build-ucrt64
```

The runner expects `c-call-analysis/build-ucrt64/libcall_analysis.dll` by default. Use `-LibraryPath` with the runner if the library is elsewhere.

### 3. Configure the dataset and optional commentary

Select your Parquet folder in the app. For Gemini commentary, copy `.env.example` to `.env` and set `GEMINI_API_KEY` locally. The key file is excluded from Git. The commentary request contains aggregate metrics.

### 4. Launch TraceWave

Double-click **Start TraceWave.bat** and keep the server window open. Visit [http://127.0.0.1:8765/](http://127.0.0.1:8765/) in a browser on the same computer.

You can also run the analysis directly from PowerShell.

```powershell
& ./run_project.ps1 -DatasetPath "C:/Data/CaDENCE/data_by_date"
```

Add `-WithAI` to request Gemini commentary after configuring the key.

## Sample findings

The included outputs describe 125,532,358 records across 98 daily files from March to June 2024. The release contains 21,901,334 drop-labelled records, or 17.45% of the sample. Drop-labelled records have a mean RSRP about 4.42 dB lower than non-drop records.

The release is enriched for dropped calls. These percentages describe the sample and cannot establish live network failure rates or a root cause. Confirming a cause requires additional network evidence.

The dataset is distributed separately under its source terms. Sample reports in `outputs/` may have different generation dates.

## Project layout

```text
TraceWave/
├── ai_tools/           Gemini client and commentary
├── c-call-analysis/    C11 library, Python adapter and reports
├── devsecops-agent/    Local project review component
├── outputs/            Saved reports, metrics and dashboard
├── webapp/             Local server, analytics views and browser interface
├── docs/
│   ├── images/         README screenshots and video cover
│   └── media/          Overview video and subtitles
├── run_project.ps1     Analysis runner
└── Start TraceWave.bat
```

## Further reading

- [C library documentation](c-call-analysis/README.md)
- [Dataset profile](outputs/CaDENCE%20Dataset%20Profile.md)
- [Sample analytics report](outputs/cadence-analytics-report.md)

TraceWave is an educational prototype for exploring released call-event data.
