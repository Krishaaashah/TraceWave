"""Local-only web interface for the network analytics project."""

from __future__ import annotations

import csv
import json
import os
import shutil
import subprocess
import sys
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from webapp import analytics_views


ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
STATIC = Path(__file__).resolve().parent / "static"
DEFAULT_DATASET = Path(os.environ.get(
    "NETWORK_DATASET_PATH",
    r"C:\Users\krisha\Desktop\incedo-project\dataset\data_by_date",
))
HOST = "127.0.0.1"
PORT = int(os.environ.get("NETWORK_APP_PORT", "8765"))
active_dataset = DEFAULT_DATASET
REPORTS = {
    "analytics": ("Analytics report", "cadence-analytics-report.md"),
    "gemini": ("Gemini commentary", "cadence-gemini-report.md"),
    "security": ("Security scan", "devsecops-findings.json"),
}
ARTIFACTS = {
    "summary": "cadence-c-summary.json",
    "daily_metrics": "cadence-daily-metrics.csv",
    "analytics": "cadence-analytics-report.md",
    "gemini": "cadence-gemini-report.md",
    "dashboard": "cadence-dataset-dashboard.html",
    "security": "devsecops-findings.json",
}

job_lock = threading.Lock()
job_state = {
    "running": False,
    "kind": None,
    "started_at": None,
    "finished_at": None,
    "exit_code": None,
    "logs": [],
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def append_log(line: str) -> None:
    # Avoid ever returning a configured key if a child process echoes it.
    key = os.environ.get("GEMINI_API_KEY", "")
    if key:
        line = line.replace(key, "[redacted]")
    with job_lock:
        job_state["logs"].append(line.rstrip("\r\n"))
        job_state["logs"] = job_state["logs"][-160:]


def run_job(kind: str, dataset_path: str = "", with_ai: bool = False) -> None:
    try:
        if kind == "pipeline":
            chosen_dataset = Path(dataset_path).expanduser() if dataset_path else DEFAULT_DATASET
            if not chosen_dataset.is_dir():
                raise FileNotFoundError(f"Dataset folder not found: {chosen_dataset}")
            powershell = shutil.which("pwsh") or shutil.which("powershell")
            if not powershell:
                raise RuntimeError("PowerShell was not found. Install PowerShell or use Windows PowerShell.")
            command = [
                powershell, "-NoLogo", "-NoProfile", "-File", str(ROOT / "run_project.ps1"),
                "-DatasetPath", str(chosen_dataset),
            ]
            if with_ai:
                command.append("-WithAI")
            cwd = ROOT
        elif kind == "security":
            command = [
                sys.executable, str(ROOT / "devsecops-agent" / "agent.py"),
                "--repo", str(ROOT), "--output", str(OUTPUTS / "devsecops-findings.json"),
            ]
            cwd = ROOT
        else:
            raise ValueError("Unknown job type.")

        creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        process = subprocess.Popen(
            command,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=creation_flags,
        )
        assert process.stdout is not None
        for line in process.stdout:
            append_log(line)
        exit_code = process.wait()
        with job_lock:
            job_state["exit_code"] = exit_code
            job_state["finished_at"] = utc_now()
            job_state["running"] = False
        append_log("Finished successfully." if exit_code == 0 else f"Stopped with exit code {exit_code}.")
    except Exception as exc:  # Keep UI errors readable; never include environment data.
        append_log(f"Could not start task: {exc}")
        with job_lock:
            job_state["exit_code"] = 1
            job_state["finished_at"] = utc_now()
            job_state["running"] = False


class Handler(BaseHTTPRequestHandler):
    server_version = "NetworkInsightLocal/1.0"

    def log_message(self, fmt: str, *args) -> None:
        # Do not write request URLs or user-supplied paths to the console log.
        return

    def _host_is_local(self) -> bool:
        host = self.headers.get("Host", "").split(":", 1)[0].strip("[]").lower()
        return host in {"127.0.0.1", "localhost"}

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, data: dict) -> None:
        self._send(status, json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self) -> None:  # noqa: N802
        if not self._host_is_local():
            self._json(403, {"error": "This app only accepts local browser connections."})
            return
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self._file(STATIC / "index.html", "text/html; charset=utf-8")
        elif parsed.path == "/dashboard":
            self._file(OUTPUTS / ARTIFACTS["dashboard"], "text/html; charset=utf-8")
        elif parsed.path == "/api/status":
            self._status()
        elif parsed.path == "/api/report":
            self._report(parse_qs(parsed.query).get("name", [""])[0])
        elif parsed.path == "/api/daily":
            self._daily()
        elif parsed.path in {"/workspace.js", "/workspace.css"}:
            mime = "text/javascript" if parsed.path.endswith(".js") else "text/css"
            self._file(STATIC / parsed.path.lstrip("/"), mime + "; charset=utf-8")
        elif parsed.path.startswith("/api/workspace/"):
            self._workspace_get(parsed.path, parse_qs(parsed.query))
        else:
            self._json(404, {"error": "Not found."})

    def _workspace_get(self, path: str, query: dict) -> None:
        arg = lambda key, default="": query.get(key, [default])[0]
        try:
            if path == "/api/workspace/health":
                result = analytics_views.health(OUTPUTS, arg("start"), arg("end"))
            elif path == "/api/workspace/dataset":
                result = {"path": str(active_dataset), "available": active_dataset.is_dir()}
            elif path == "/api/workspace/investigate":
                result = analytics_views.investigate(active_dataset, arg("date"), arg("outcome"),
                    arg("rat"), arg("handover"), int(arg("offset", "0")))
            elif path == "/api/workspace/history":
                result = {"items": analytics_views.history_list(OUTPUTS)}
            elif path == "/api/workspace/snapshot":
                self._send(200, analytics_views.snapshot_report(OUTPUTS, arg("id"), arg("kind")).encode(),
                           "text/plain; charset=utf-8")
                return
            else:
                self._json(404, {"error": "View not found."})
                return
            self._json(200, result)
        except (ValueError, FileNotFoundError, ImportError, OSError) as exc:
            self._json(400, {"error": str(exc)})

    def do_POST(self) -> None:  # noqa: N802
        if not self._host_is_local():
            self._json(403, {"error": "This app only accepts local browser connections."})
            return
        origin = self.headers.get("Origin")
        if origin and urlparse(origin).hostname not in {"127.0.0.1", "localhost"}:
            self._json(403, {"error": "Cross-origin requests are not allowed."})
            return
        if self.path == "/api/workspace/dataset":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 4096:
                    raise ValueError("Invalid request size.")
                data = json.loads(self.rfile.read(length))
                folder = Path(str(data.get("path", ""))).expanduser()
                if not folder.is_dir() or not any(folder.glob("date=*/*.parquet")):
                    raise ValueError("Choose a folder containing date=YYYY-MM-DD Parquet partitions.")
                global active_dataset
                active_dataset = folder.resolve()
                self._json(200, {"path": str(active_dataset), "available": True})
            except (ValueError, OSError) as exc:
                self._json(400, {"error": str(exc)})
            return
        if self.path == "/api/workspace/answer":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 4096:
                    raise ValueError("Invalid request size.")
                data = json.loads(self.rfile.read(length))
                self._json(200, analytics_views.answer(OUTPUTS, str(data.get("question", "")),
                                                       bool(data.get("use_ai", False))))
            except (ValueError, OSError, KeyError) as exc:
                self._json(400, {"error": str(exc)})
            return
        if self.path == "/api/workspace/snapshot":
            try:
                self._json(200, analytics_views.save_snapshot(OUTPUTS))
            except OSError as exc:
                self._json(400, {"error": str(exc)})
            return
        if self.path != "/api/run":
            self._json(404, {"error": "Not found."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 0 or length > 4096:
                raise ValueError("Request was too large.")
            data = json.loads(self.rfile.read(length) or b"{}")
            kind = data.get("kind", "pipeline")
            with_ai = bool(data.get("with_ai", False))
            dataset_path = str(data.get("dataset_path", "")).strip()
            if kind not in {"pipeline", "security"}:
                raise ValueError("Choose a valid task.")
        except (ValueError, json.JSONDecodeError) as exc:
            self._json(400, {"error": str(exc)})
            return

        with job_lock:
            if job_state["running"]:
                self._json(409, {"error": "A task is already running."})
                return
            job_state.update({
                "running": True,
                "kind": kind,
                "started_at": utc_now(),
                "finished_at": None,
                "exit_code": None,
                "logs": [],
            })
            if kind == "pipeline":
                active_dataset = Path(dataset_path).expanduser() if dataset_path else DEFAULT_DATASET
        threading.Thread(target=run_job, args=(kind, dataset_path, with_ai), daemon=True).start()
        self._json(202, {"accepted": True})

    def _file(self, path: Path, content_type: str) -> None:
        if not path.is_file():
            self._json(404, {"error": "This view is not available yet. Run the analysis first."})
            return
        self._send(200, path.read_bytes(), content_type)

    def _status(self) -> None:
        with job_lock:
            job = dict(job_state)
            job["logs"] = list(job_state["logs"])
        artifacts = {}
        for key, filename in ARTIFACTS.items():
            path = OUTPUTS / filename
            artifacts[key] = {
                "exists": path.is_file(),
                "updated_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds") if path.is_file() else None,
            }
        summary_path = OUTPUTS / ARTIFACTS["summary"]
        summary = None
        if summary_path.is_file():
            try:
                document = json.loads(summary_path.read_text(encoding="utf-8"))
                dataset = document.get("dataset", {})
                analysis = document.get("analysis", {})
                summary = {
                    "events": analysis.get("total_events"),
                    "drop_labeled": analysis.get("drop_labeled_events"),
                    "drop_share": analysis.get("drop_labeled_share_within_release"),
                    "date_start": dataset.get("date_start"),
                    "date_end": dataset.get("date_end"),
                    "partitions": dataset.get("parquet_files"),
                }
            except (OSError, json.JSONDecodeError):
                summary = None
        findings = None
        security_path = OUTPUTS / ARTIFACTS["security"]
        if security_path.is_file():
            try:
                findings_doc = json.loads(security_path.read_text(encoding="utf-8"))
                findings = len(findings_doc.get("findings", []))
            except (OSError, json.JSONDecodeError):
                findings = None
        self._json(200, {"job": job, "artifacts": artifacts, "summary": summary, "security_findings": findings})

    def _report(self, name: str) -> None:
        if name not in REPORTS:
            self._json(404, {"error": "Report not found."})
            return
        label, filename = REPORTS[name]
        path = OUTPUTS / filename
        if not path.is_file():
            self._json(404, {"error": f"{label} has not been generated yet."})
            return
        self._send(200, path.read_bytes(), "text/plain; charset=utf-8")

    def _daily(self) -> None:
        path = OUTPUTS / ARTIFACTS["daily_metrics"]
        if not path.is_file():
            self._json(404, {"error": "Daily metrics are not available yet."})
            return
        try:
            with path.open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            self._json(200, {"days": rows})
        except (OSError, csv.Error) as exc:
            self._json(500, {"error": f"Could not read daily metrics: {exc}"})


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main() -> None:
    if not (ROOT / "run_project.ps1").is_file():
        raise SystemExit("Project runner not found next to webapp.")
    server = LocalServer((HOST, PORT), Handler)
    print(f"TraceWave is available at http://{HOST}:{PORT}")
    print("Keep this window open while using the app. Press Ctrl+C to stop it.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
