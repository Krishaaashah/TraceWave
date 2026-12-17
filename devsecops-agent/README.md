# Local DevSecOps Review Agent

This is a small read-only security review agent. It scans source and configuration files for a short set of risky patterns, emits JSON findings, and reports which maintained scanners are available on `PATH`.

## Run

From the project root:

```powershell
python .\devsecops-agent\agent.py --repo . --output .\outputs\devsecops-findings.json
```

The scan does not modify project files, execute findings, or send source to an external service. Credential-like evidence is redacted. Every match is a review lead, not a confirmed vulnerability.

To request Gemini triage explicitly, set `GEMINI_API_KEY` in the local environment and run:

```powershell
python .\devsecops-agent\agent.py --repo . --ai-triage --output .\outputs\devsecops-findings.json
```

That request sends finding IDs, severity, rule titles, relative paths, and line numbers only. It excludes source lines and never applies fixes. Set `GEMINI_MODEL` to override the default model.

## Current scope

- Potential hard-coded credentials and AWS access-key patterns
- Risky Python subprocess, evaluation, and pickle patterns
- Risky C string and shell-command APIs
- Availability checks for Gitleaks, Semgrep, Bandit, pip-audit, and Trivy

The current local scan is deterministic. Dependency vulnerability checks run only when a supported scanner is installed and network access is available. The agent does not auto-apply fixes.
