"""A small, read-only DevSecOps review agent for this project."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_tools.gemini_client import GeminiError  # noqa: E402
from ai_tools.security_triage import triage  # noqa: E402


SKIP_DIRS = {
    ".git", ".venv", "venv", "node_modules", "build", "build-mingw",
    "build-ucrt64", "zig-cache", "zig-global-cache", "toolchain", "dataset", "data",
    "__pycache__",
}
TEXT_SUFFIXES = {
    ".c", ".h", ".py", ".toml", ".yml", ".yaml", ".json", ".sh",
    ".ps1", ".bat", ".cmake", ".txt", ".md", ".ini", ".cfg",
}
MAX_FILE_BYTES = 1_000_000

RULES = [
    (
        "SECRET001", "high", "Possible hard-coded credential",
        re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|secret[_-]?key|password)\b\s*[:=]\s*(['\"])(?!your_|example|changeme|placeholder)[^'\"\s]{12,}\2"),
        "Move real credentials to a secret store or environment variable; rotate exposed credentials.",
    ),
    (
        "SECRET002", "critical", "Possible AWS access key",
        re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
        "Revoke the key immediately if it is real; store credentials outside source control.",
    ),
    (
        "PYSEC001", "high", "Subprocess invoked with shell=True",
        re.compile(r"subprocess\.(?:run|Popen|call|check_call|check_output)\s*\([\s\S]{0,400}?\bshell\s*=\s*True"),
        "Prefer an argument list with shell=False; validate any unavoidable dynamic input.",
    ),
    (
        "PYSEC002", "high", "Dynamic evaluation or deserialization",
        re.compile(r"\b(?:eval|exec)\s*\(|\bpickle\.(?:load|loads)\s*\("),
        "Avoid evaluating untrusted input; use a constrained data format and parser.",
    ),
    (
        "CSEC001", "high", "Potentially unsafe C string or command API",
        re.compile(r"\b(?:gets|strcpy|strcat|sprintf|system)\s*\("),
        "Review buffer bounds and input provenance; prefer bounded APIs and avoid shell commands.",
    ),
]


def iter_source_files(root: Path):
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        relative = path.relative_to(root)
        if any(part in SKIP_DIRS for part in relative.parts):
            continue
        try:
            if path.stat().st_size > MAX_FILE_BYTES:
                continue
        except OSError:
            continue
        yield path


def scan_file(path: Path, root: Path) -> list[dict]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return []
    findings = []
    for rule_id, severity, title, pattern, advice in RULES:
        for match in pattern.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            evidence = (
                "Credential-like value redacted."
                if rule_id.startswith("SECRET")
                else text.splitlines()[line - 1].strip()[:240]
            )
            findings.append({
                "id": rule_id,
                "severity": severity,
                "title": title,
                "file": path.relative_to(root).as_posix(),
                "line": line,
                "evidence": evidence,
                "recommendation": advice,
                "confidence": "review-required",
            })
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, default=Path("outputs/devsecops-findings.json"))
    parser.add_argument("--ai-triage", action="store_true", help="Send sanitized finding metadata to Gemini for advisory triage")
    args = parser.parse_args()
    root = args.repo.resolve()
    if not root.is_dir():
        raise NotADirectoryError(root)

    files = list(iter_source_files(root))
    findings = [finding for path in files for finding in scan_file(path, root)]
    order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    findings.sort(key=lambda item: (order[item["severity"]], item["file"], item["line"]))
    tools = {
        name: shutil.which(name)
        for name in ("gitleaks", "semgrep", "bandit", "pip-audit", "trivy")
    }
    tools = {name: path for name, path in tools.items() if path}
    ai_result = {"status": "not_requested"}
    if args.ai_triage:
        try:
            ai_result = triage(findings)
        except (GeminiError, ValueError) as exc:
            parser.error(str(exc))
    result = {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "repository": str(root),
        "mode": "read-only scan; local rules are deterministic; no files changed",
        "external_ai_request": (
            "Gemini received finding IDs, severity, rule titles, relative file paths, and line numbers only."
            if ai_result.get("status") == "completed"
            else "No findings were sent to an external AI service."
        ),
        "files_scanned": len(files),
        "external_scanners_available": tools,
        "ai_triage": ai_result,
        "finding_counts": {
            severity: sum(item["severity"] == severity for item in findings)
            for severity in ("critical", "high", "medium", "low")
        },
        "findings": findings,
        "limitations": [
            "This is a starter rule set, not a replacement for a maintained SAST, secret, or dependency scanner.",
            "Matches require human review and may be false positives.",
            "Dependency vulnerability checks require an installed scanner and network access.",
        ],
    }
    output = args.output if args.output.is_absolute() else root / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Scanned {len(files)} source/configuration files; found {len(findings)} review items.")
    print(f"Available external scanners: {', '.join(tools) if tools else 'none detected'}.")
    print(f"Wrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
