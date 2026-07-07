from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[1]


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_doctor_manifest_structure_passes_for_valid_manifest(tmp_path: Path) -> None:
    module = load_module(ROOT / "scripts" / "doctor.py", "doctor_manifest_test")
    manifest = tmp_path / "MANIFEST.sha256"
    manifest.write_text(
        "0" * 64 + "  data/example.txt\n" + "a" * 64 + "  data/nested/example.json\n",
        encoding="utf-8",
    )

    result = module.check_data_manifest(
        {"path": str(manifest), "required_paths": ["data/example.txt"]}
    )

    assert result.passed is True
    assert "2 entries" in result.message


def test_doctor_manifest_pack_entries_satisfy_legacy_required_paths(tmp_path: Path) -> None:
    """Event-pack entries must satisfy legacy-form required_paths (dual layout)."""
    module = load_module(ROOT / "scripts" / "doctor.py", "doctor_pack_manifest_test")
    manifest = tmp_path / "MANIFEST.sha256"
    manifest.write_text(
        "0" * 64 + "  data/events/camp2018/example.txt\n",
        encoding="utf-8",
    )

    result = module.check_data_manifest(
        {"path": str(manifest), "required_paths": ["data/example.txt"]}
    )

    assert result.passed is True


def test_doctor_manifest_structure_fails_for_bad_paths(tmp_path: Path) -> None:
    module = load_module(ROOT / "scripts" / "doctor.py", "doctor_bad_manifest_test")
    manifest = tmp_path / "MANIFEST.sha256"
    manifest.write_text("0" * 64 + "  ../outside.txt\n", encoding="utf-8")

    result = module.check_data_manifest({"path": str(manifest), "required_paths": []})

    assert result.passed is False
    assert "invalid data path" in result.message


def test_doctor_flags_stale_heartbeat(tmp_path: Path, monkeypatch) -> None:
    module = load_module(ROOT / "scripts" / "doctor.py", "doctor_heartbeat_test")
    heartbeat = tmp_path / "heartbeat-long-job.txt"
    heartbeat.write_text("100 running\n", encoding="utf-8")
    old = time.time() - 25 * 60
    os.utime(heartbeat, (old, old))
    monkeypatch.setenv("DOCTOR_NOW_EPOCH", str(time.time()))

    result = module.check_heartbeats(
        {"dir": str(tmp_path), "pattern": "heartbeat-*.txt", "max_age_minutes": 20}
    )

    assert result.passed is False
    assert "stalled" in result.message


def test_doctor_canary_status_requires_fresh_pass(tmp_path: Path, monkeypatch) -> None:
    module = load_module(ROOT / "scripts" / "doctor.py", "doctor_canary_test")
    status = tmp_path / "canary-status.json"
    now = 123456
    status.write_text(
        json.dumps(
            {
                "status": "pass",
                "checked_at_epoch": now,
                "checks": {"github": {"status": "pass"}},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("DOCTOR_NOW_EPOCH", str(now + 60))

    result = module.check_canary({"path": str(status), "max_age_minutes": 30})

    assert result.passed is True


def test_doctor_returns_nonzero_when_any_check_fails(tmp_path: Path, monkeypatch, capsys) -> None:
    module = load_module(ROOT / "scripts" / "doctor.py", "doctor_main_test")
    config = tmp_path / "doctor.json"
    config.write_text("{}", encoding="utf-8")

    monkeypatch.setattr(module, "load_config", lambda path: {})
    monkeypatch.setattr(
        module,
        "run_checks",
        lambda config: [
            module.CheckResult("first", True, "ok"),
            module.CheckResult("second", False, "bad"),
        ],
    )

    assert module.main(["--config", str(config)]) == 1
    output = capsys.readouterr().out
    assert "PASS first" in output
    assert "FAIL second" in output


def test_heartbeat_helper_sanitizes_job_and_writes_epoch(tmp_path: Path) -> None:
    module = load_module(ROOT / "scripts" / "heartbeat.py", "heartbeat_helper_test")

    path = module.write_heartbeat("daily doctor", "running", directory=tmp_path)

    assert path == tmp_path / "heartbeat-daily-doctor.txt"
    parts = path.read_text(encoding="utf-8").split()
    assert len(parts) == 2
    assert parts[0].isdigit()
    assert parts[1] == "running"


def test_canary_writes_sanitized_failure_status(tmp_path: Path, monkeypatch) -> None:
    module = load_module(ROOT / "scripts" / "canary_probe.py", "canary_test")
    output = tmp_path / "canary-status.json"

    monkeypatch.setattr(
        module.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=1,
            stdout="",
            stderr="bad token abc123",
        ),
    )
    monkeypatch.setattr(module, "notion_token", lambda: "secret-notion-token")
    monkeypatch.setattr(
        module,
        "http_request",
        lambda *args, **kwargs: (200, "{}") if "notion" in args[0] else (404, "unknown"),
    )
    monkeypatch.setenv("DISCORD_WEBHOOK_URL", "https://discord.test/webhook/secret")

    assert module.main(["--output", str(output)]) == 1
    status = json.loads(output.read_text(encoding="utf-8"))

    assert status["status"] == "fail"
    assert status["checks"]["github"]["message"] == "service returned an auth/reachability error"
    assert "secret" not in json.dumps(status)


def test_canary_mock_pass_writes_passing_status(tmp_path: Path) -> None:
    output = tmp_path / "canary-status.json"
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "canary_probe.py"),
            "--mock-pass",
            "--output",
            str(output),
        ],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    assert result.returncode == 0
    status = json.loads(output.read_text(encoding="utf-8"))
    assert status["status"] == "pass"
    assert set(status["checks"]) == {"github", "notion", "discord"}


def test_backup_data_copies_verifies_and_prunes(tmp_path: Path) -> None:
    source = tmp_path / "source"
    dest = tmp_path / "backups"
    data_dir = source / "data"
    data_dir.mkdir(parents=True)
    payload = data_dir / "example.txt"
    payload.write_text("locked data\n", encoding="utf-8")
    digest = hashlib.sha256(payload.read_bytes()).hexdigest()
    (data_dir / "MANIFEST.sha256").write_text(
        f"{digest}  data/example.txt\n",
        encoding="utf-8",
    )
    (source / "agent_validation_receipt.json").write_text("{}\n", encoding="utf-8")
    (source / "REPRODUCTION.md").write_text("# receipt\n", encoding="utf-8")
    for index in range(4):
        old = dest / f"2026010{index}T000000Z"
        old.mkdir(parents=True)

    env = {**os.environ, "BACKUP_SOURCE": str(source), "BACKUP_DEST": str(dest)}
    result = subprocess.run(
        ["sh", str(ROOT / "scripts" / "backup_data.sh")],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
        env=env,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    snapshots = sorted(path.name for path in dest.iterdir() if path.is_dir())
    assert len(snapshots) == 3
    newest = max(dest.iterdir(), key=lambda path: path.name)
    assert (newest / "data" / "example.txt").read_text(encoding="utf-8") == "locked data\n"
    assert (newest / "agent_validation_receipt.json").exists()


def test_cron_installer_prints_without_installing() -> None:
    result = subprocess.run(
        ["sh", str(ROOT / "scripts" / "install_daily_doctor_cron.sh"), "--print"],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    assert result.returncode == 0
    assert "daily_doctor.sh" in result.stdout
    assert "crontab" not in result.stdout


def test_ops_cron_installer_prints_canary_and_doctor_without_installing() -> None:
    result = subprocess.run(
        ["sh", str(ROOT / "scripts" / "install_ops_crons.sh"), "--print"],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    assert result.returncode == 0
    assert "canary_probe.py" in result.stdout
    assert "daily_doctor.sh" in result.stdout
    assert "crontab" not in result.stdout
