#!/usr/bin/env python3
"""Deterministic operational health check for the repo's local org surface."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data_paths import (  # noqa: E402  (path bootstrap must precede import)
    legacy_relpath,
    resolve_manifest_path,
)
DEFAULT_CONFIG = ROOT / "ops" / "doctor_config.json"
HEX = set("0123456789abcdef")


@dataclass(frozen=True)
class CheckResult:
    name: str
    passed: bool
    message: str


def expand_path(value: str, *, root: Path = ROOT) -> Path:
    path = Path(os.path.expandvars(os.path.expanduser(value)))
    return path if path.is_absolute() else root / path


def now_epoch() -> float:
    override = os.environ.get("DOCTOR_NOW_EPOCH")
    return float(override) if override else time.time()


def load_config(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def run_command(args: list[str], *, cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, check=False, capture_output=True, text=True, cwd=cwd)


def check_gateway(config: dict[str, Any]) -> CheckResult:
    host = os.environ.get("DOCTOR_GATEWAY_HOST", str(config.get("host", "127.0.0.1")))
    port = int(os.environ.get("DOCTOR_GATEWAY_PORT", str(config.get("port", 18789))))
    timeout = float(config.get("timeout_seconds", 2.0))
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return CheckResult("gateway up", True, f"{host}:{port} reachable")
    except OSError as exc:
        return CheckResult("gateway up", False, f"{host}:{port} not reachable: {exc}")


def check_crons(crons: list[dict[str, Any]]) -> CheckResult:
    result = run_command(["crontab", "-l"])
    if result.returncode != 0:
        return CheckResult("engineering crons", False, "crontab is unavailable or empty")

    body = result.stdout
    failures: list[str] = []
    details: list[str] = []
    current = now_epoch()
    for cron in crons:
        name = str(cron["name"])
        match = str(cron["match"])
        enabled = any(match in line and not line.lstrip().startswith("#") for line in body.splitlines())
        if not enabled:
            failures.append(f"{name} missing")
            continue

        log_value = cron.get("last_run_log")
        if not log_value:
            details.append(f"{name} enabled")
            continue

        log_path = expand_path(str(log_value))
        if not log_path.exists():
            failures.append(f"{name} log missing")
            continue

        age_minutes = (current - log_path.stat().st_mtime) / 60
        max_age = float(cron.get("max_age_minutes", 60))
        if age_minutes > max_age:
            failures.append(f"{name} stale log {age_minutes:.1f}m")
            continue

        tail = "\n".join(log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-20:])
        fail_patterns = [str(pattern) for pattern in cron.get("fail_patterns", [])]
        matched = [pattern for pattern in fail_patterns if pattern in tail]
        if matched:
            failures.append(f"{name} log has failure marker {', '.join(matched)}")
            continue

        details.append(f"{name} enabled, last log {age_minutes:.1f}m")

    passed = not failures
    message = "; ".join(details + failures) if details or failures else "no configured crons"
    return CheckResult("engineering crons", passed, message)


def check_watchers(watchers: list[dict[str, Any]]) -> CheckResult:
    failures = []
    for watcher in watchers:
        path = expand_path(str(watcher["path"]))
        if not path.exists():
            failures.append(str(watcher["name"]))
    if failures:
        return CheckResult("deterministic watchers", False, "missing: " + ", ".join(failures))
    return CheckResult("deterministic watchers", True, f"{len(watchers)} configured watcher marker(s)")


def parse_manifest_structure(path: Path) -> tuple[list[str], list[str]]:
    entries: list[str] = []
    errors: list[str] = []
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split(maxsplit=1)
        if len(parts) != 2:
            errors.append(f"line {line_number}: expected '<sha256>  <path>'")
            continue
        digest, rel_path = parts
        if len(digest) != 64 or any(char not in HEX for char in digest):
            errors.append(f"line {line_number}: invalid sha256")
        rel = Path(rel_path)
        if rel_path.startswith("/") or ".." in rel.parts or not rel_path.startswith("data/"):
            errors.append(f"line {line_number}: invalid data path")
        entries.append(rel_path)
    if not entries:
        errors.append("manifest has no entries")
    return entries, errors


def check_data_manifest(config: dict[str, Any]) -> CheckResult:
    if "path" in config:
        manifest = expand_path(str(config["path"]))
    else:
        # Dual-layout: camp2018 event-pack manifest first, legacy fallback.
        manifest = resolve_manifest_path("camp2018", root=ROOT / "data")
    if not manifest.exists():
        return CheckResult("data manifest structure", False, f"{manifest} missing")
    entries, errors = parse_manifest_structure(manifest)
    required = set(config.get("required_paths", []))
    # required_paths stay in legacy form; match entries in either layout.
    known = set(entries) | {"data/" + legacy_relpath(entry) for entry in entries}
    missing_required = sorted(required - known)
    if missing_required:
        errors.append("missing required paths: " + ", ".join(missing_required))
    if errors:
        return CheckResult("data manifest structure", False, "; ".join(errors[:5]))
    return CheckResult("data manifest structure", True, f"{len(entries)} entries parse in structure mode")


def check_disk_space(config: dict[str, Any]) -> CheckResult:
    path = expand_path(str(config.get("path", ".")))
    min_free_gb = float(os.environ.get("DOCTOR_MIN_FREE_GB", str(config.get("min_free_gb", 5))))
    usage = shutil.disk_usage(path)
    free_gb = usage.free / (1024**3)
    passed = free_gb >= min_free_gb
    return CheckResult(
        "disk space",
        passed,
        f"{free_gb:.1f} GB free at {path} (minimum {min_free_gb:.1f} GB)",
    )


def check_worktrees(config: dict[str, Any]) -> CheckResult:
    root = expand_path(str(config.get("root", ".")))
    max_count = int(os.environ.get("DOCTOR_MAX_WORKTREES", str(config.get("max_count", 12))))
    result = run_command(["git", "worktree", "list", "--porcelain"], cwd=root)
    if result.returncode != 0:
        return CheckResult("worktree count", False, "git worktree list failed")
    count = sum(1 for line in result.stdout.splitlines() if line.startswith("worktree "))
    return CheckResult("worktree count", count <= max_count, f"{count} worktree(s), maximum {max_count}")


def listeners_for_port(port: int) -> list[str]:
    result = run_command(["lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN"])
    if result.returncode != 0:
        return []
    listeners = []
    for line in result.stdout.splitlines()[1:]:
        parts = line.split()
        if len(parts) < 2:
            continue
        pid = parts[1]
        command = run_command(["ps", "-p", pid, "-o", "command="]).stdout.strip()
        listeners.append(command or line)
    return listeners


def check_gate_ports(ports: list[dict[str, Any]]) -> CheckResult:
    failures = []
    details = []
    for item in ports:
        port = int(item["port"])
        expected = str(item.get("expected_command_contains", "")).lower()
        listeners = listeners_for_port(port)
        if not listeners:
            failures.append(f"{port} has no listener")
            continue
        unexpected = [line for line in listeners if expected and expected not in line.lower()]
        if unexpected:
            failures.append(f"{port} listener command does not match {expected}")
            continue
        unique_listeners = len(set(listeners))
        details.append(f"{port} has {unique_listeners} expected listener process(es)")
    passed = not failures
    message = "; ".join(details + failures) if details or failures else "no configured gate ports"
    return CheckResult("orphan gate-port processes", passed, message)


def check_heartbeats(config: dict[str, Any]) -> CheckResult:
    directory = Path(os.environ.get("DOCTOR_HEARTBEAT_DIR", str(expand_path(str(config.get("dir", "/tmp"))))))
    pattern = str(config.get("pattern", "heartbeat-*.txt"))
    max_age = float(os.environ.get("DOCTOR_HEARTBEAT_MAX_AGE_MINUTES", str(config.get("max_age_minutes", 20))))
    current = now_epoch()
    stale = []
    files = sorted(directory.glob(pattern))
    for path in files:
        age_minutes = (current - path.stat().st_mtime) / 60
        if age_minutes > max_age:
            stale.append(f"{path.name} {age_minutes:.1f}m")
    if stale:
        return CheckResult("heartbeats fresh", False, "stalled: " + ", ".join(stale))
    return CheckResult("heartbeats fresh", True, f"{len(files)} heartbeat file(s) within {max_age:.0f}m")


def check_canary(config: dict[str, Any]) -> CheckResult:
    path = Path(os.environ.get("DOCTOR_CANARY_PATH", str(expand_path(str(config.get("path", "/tmp/canary-status.json"))))))
    max_age = float(os.environ.get("DOCTOR_CANARY_MAX_AGE_MINUTES", str(config.get("max_age_minutes", 30))))
    if not path.exists():
        return CheckResult("canary status", False, f"{path} missing")
    try:
        status = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return CheckResult("canary status", False, f"invalid json: {exc}")
    checked_at = float(status.get("checked_at_epoch", 0))
    age_minutes = (now_epoch() - checked_at) / 60
    if age_minutes > max_age:
        return CheckResult("canary status", False, f"stale {age_minutes:.1f}m")
    if status.get("status") != "pass":
        failing = [
            str(name)
            for name, check in dict(status.get("checks", {})).items()
            if dict(check).get("status") != "pass"
        ]
        return CheckResult("canary status", False, "failing: " + ", ".join(failing))
    return CheckResult("canary status", True, f"pass, {age_minutes:.1f}m old")


def run_checks(config: dict[str, Any]) -> list[CheckResult]:
    return [
        check_gateway(dict(config["gateway"])),
        check_crons(list(config.get("engineering_crons", []))),
        check_watchers(list(config.get("deterministic_watchers", []))),
        check_data_manifest(dict(config["data_manifest"])),
        check_disk_space(dict(config["disk_space"])),
        check_worktrees(dict(config["worktrees"])),
        check_gate_ports(list(config.get("gate_ports", []))),
        check_heartbeats(dict(config["heartbeats"])),
        check_canary(dict(config["canary"])),
    ]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        type=Path,
        default=Path(os.environ.get("DOCTOR_CONFIG", DEFAULT_CONFIG)),
        help="Doctor config JSON. Defaults to ops/doctor_config.json.",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable results.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = load_config(args.config if args.config.is_absolute() else ROOT / args.config)
    results = run_checks(config)
    passed = all(result.passed for result in results)
    if args.json:
        print(
            json.dumps(
                {
                    "status": "pass" if passed else "fail",
                    "checks": [result.__dict__ for result in results],
                },
                indent=2,
            )
        )
    else:
        for result in results:
            status = "PASS" if result.passed else "FAIL"
            print(f"{status} {result.name}: {result.message}")
        print(f"doctor: {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
