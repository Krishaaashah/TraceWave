# Network Operations AI Prototype — Foundation

## Purpose

Build a local, demonstrable prototype that analyzes public real-world telecom call-event data and network activity, produces evidence-based explanations, and shows a separate AI-assisted DevSecOps review workflow.

This is a prototype foundation, not a production deployment specification. The brief does not define the data formats, operational environment, or success targets, so the assumptions below are explicit and easy to revise.

## Initial assumptions

1. “Call logs” means telecom call detail records (CDRs). This must be confirmed before using real data.
2. The first version uses public, anonymized real-world data. We will not treat generated fake records as the project dataset.
3. The program runs locally from the command line. It does not connect to company systems.
4. Numeric analytics are computed by normal, deterministic code. AI may explain computed results, but it does not invent or calculate the underlying measurements.
5. AI access is optional and configured behind a replaceable provider interface. The prototype can still produce a deterministic report without a model connection.
6. The DevSecOps agent is read-only: it reviews supplied findings or a local sample and recommends actions. It cannot merge, deploy, change permissions, or modify production systems.

## First-version scope

### A. C call-analysis library

- Accept normalized call records from the application layer.
- Calculate total calls, failed calls, dropped calls, and corresponding rates.
- Group results by time window and region/site.
- Return structured results and clear errors for invalid input.

### B. Network metrics and report

- Read normalized network metric rows from CSV.
- Calculate simple summaries and flag anomalies using documented baseline/threshold rules.
- Produce a report containing the metric, time, affected region/site, observed value, comparison value, and evidence.
- Optionally ask an AI provider to turn those results into a short plain-language explanation.

### C. DevSecOps agent demonstration

- Accept a supplied security finding or sample scanner output.
- Summarize the issue, explain its evidence, and suggest a remediation.
- Require a human to carry out and approve any change.

## Proposed local architecture

```text
CSV sample data
     │
     ├── Call records → Python input adapter → C analytics library
     │                                      └→ structured result
     │
     └── Network metrics → Python analytics/report layer
                                           ├→ deterministic anomaly findings
                                           └→ optional AI explanation

Sample security findings → DevSecOps review module → recommendation report
```

- **C:** C11 library with a small documented C API. It receives typed, normalized records; parsing files is handled outside the C core.
- **Python:** local command-line orchestration, CSV loading, report generation, and optional AI integration.
- **Data exchange:** Read the source formats supplied by the public datasets (including Parquet and CSV); use JSON for structured results and reports.
- **Build:** CMake for the C library, with a simple documented local run workflow.
- **AI boundary:** send only the minimum necessary aggregate findings for explanation; do not send raw call records by default.

## Public data plan

### Primary dataset: CaDENCE call-disconnection events

- Source: [CaDENCE on Zenodo](https://doi.org/10.5281/zenodo.18918866), described in the [dataset article](https://pmc.ncbi.nlm.nih.gov/articles/PMC13602033/).
- This is anonymized event data collected from real consumer Android devices. Each row represents a call-disconnection event and includes a dropped/non-dropped label plus mobile-network and radio-signal context.
- The downloaded package is present at `Desktop/incedo-project/dataset`: 98 date-partitioned Parquet files totaling 511,698,251 bytes (125,532,358 records), plus a 9,624-row CSV preview. The package README says the preview is for schema inspection, not statistical analysis; use the Parquet release for analysis.
- The included `DATA_LICENSE.txt` and `CITATION.cff` specify CC BY-NC 4.0. This is a personal learning/hiring assignment, so use the data with attribution and follow the license terms. If the work is later incorporated into a commercial company product or service, obtain permission first.
- Important limitation: the release intentionally includes a much larger share of dropped calls than appeared in the source population. Use it to study drop patterns and exercise the pipeline; do not report its dropped-call percentage as a real-world network drop rate.
- It is device telemetry from one manufacturer, not a complete operator CDR or network-counter feed. It cannot by itself establish the root cause of an outage.

### Secondary dataset: Telecom Italia Big Data Challenge

- Source: [Telecom Italia open data catalog](https://theodi.fbk.eu/openbigdata/).
- It provides anonymized CDR-derived telecommunications activity, aggregated by geographic grid and 10-minute time slots for Milan and Trentino, covering late 2013.
- This is useful for exploring time-based activity patterns and anomaly reporting. It is aggregated activity, not per-call success/drop records and not equipment performance counters.
- The catalog states that the data are under the Open Database License (ODbL), which requires attribution and share-alike for derived databases. Review the license before redistributing results or data.

### What these sources let us demonstrate

Use CaDENCE first for call-drop analysis and patterns associated with radio/network context. Use Telecom Italia separately for activity-volume trends. Do not join them and claim a common root cause: they differ in geography, time period, and measurement meaning. For RCA that correlates actual incidents with operator network counters, we will eventually need a matching public dataset or company-approved data.
## Explicitly out of scope for the first version

- Production network access or automatic remediation
- Training a custom AI model
- Claims that an anomaly is a confirmed root cause
- Real customer-identifiable call records
- Real-time streaming, multi-user accounts, dashboards, or high availability
- Automated code merges, deployments, or cloud changes

## Completion criteria

The prototype is ready to demonstrate when:

1. A user can run it locally using the public dataset preview and documented commands.
2. The C library returns call totals and rates for the sample data.
3. The network workflow produces at least one explained anomaly from an intentionally unusual sample value.
4. The report distinguishes measured evidence from an AI-generated explanation and can be generated without AI credentials.
5. The DevSecOps demo produces a recommendation from sample security findings and does not perform actions on its own.
6. The documentation explains assumptions, input fields, limitations, and how company-provided data or policies would change the design.

## Decisions to revisit when company details arrive

- Meaning and schema of “call logs”
- Required network KPIs, thresholds, and anomaly evaluation method
- Approved AI provider, data handling rules, and whether external model calls are allowed
- Supported operating systems, compilers, and integration requirements for the C library
- Expected data volume, runtime targets, and report format
- DevSecOps tools, permissions, approval flow, and audit requirements
- Company success measures and delivery deadline



