#!/usr/bin/env python3
"""Deterministic auth/reachability canary for GitHub, Notion, and Discord."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


DEFAULT_STATUS = Path("/tmp/canary-status.json")
NOTION_VERSION = "2022-06-28"


def sanitized(message: str) -> str:
    blocked = ["token", "secret", "authorization", "webhook"]
    lowered = message.lower()
    if any(word in lowered for word in blocked):
        return "service returned an auth/reachability error"
    return message[:240]


def check_github() -> dict[str, str]:
    result = subprocess.run(["gh", "api", "user"], check=False, capture_output=True, text=True)
    if result.returncode == 0:
        return {"status": "pass", "message": "gh api user succeeded"}
    return {"status": "fail", "message": sanitized(result.stderr or result.stdout or "gh failed")}


def notion_token() -> str | None:
    if os.environ.get("NOTION_TOKEN"):
        return os.environ["NOTION_TOKEN"]
    config_path = Path(os.path.expanduser(os.environ.get("NOTION_CONFIG", "~/.openclaw/data/notion_config.json")))
    if config_path.exists():
        try:
            data = json.loads(config_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return None
        return data.get("api_key") or data.get("notion_api_key")
    return None


def http_request(url: str, *, method: str = "GET", headers: dict[str, str] | None = None, data: bytes | None = None) -> tuple[int, str]:
    request = urllib.request.Request(url, method=method, headers=headers or {}, data=data)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, response.read(512).decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(512).decode("utf-8", errors="replace")
    except urllib.error.URLError as exc:
        return 0, str(exc.reason)


def check_notion() -> dict[str, str]:
    token = notion_token()
    if not token:
        return {"status": "fail", "message": "Notion token is not configured"}
    status, body = http_request(
        "https://api.notion.com/v1/users/me",
        headers={"Authorization": f"Bearer {token}", "Notion-Version": NOTION_VERSION},
    )
    if 200 <= status < 300:
        return {"status": "pass", "message": "Notion auth succeeded"}
    return {"status": "fail", "message": sanitized(f"Notion returned {status}: {body}")}


def check_discord() -> dict[str, str]:
    url = os.environ.get("DISCORD_WEBHOOK_URL") or os.environ.get("AGENT_RUNS_WEBHOOK_URL")
    if not url:
        return {"status": "fail", "message": "Discord webhook URL is not configured"}
    if os.environ.get("CANARY_DISCORD_SEND") == "1":
        payload = json.dumps({"content": "canary: deterministic reachability check"}).encode()
        status, body = http_request(
            url,
            method="POST",
            headers={"Content-Type": "application/json"},
            data=payload,
        )
        if status in {200, 204}:
            return {"status": "pass", "message": "Discord webhook post succeeded"}
        return {"status": "fail", "message": sanitized(f"Discord returned {status}: {body}")}
    status, body = http_request(url)
    if 200 <= status < 300:
        return {"status": "pass", "message": "Discord webhook metadata reachable"}
    return {"status": "fail", "message": sanitized(f"Discord returned {status}: {body}")}


def build_status(checks: dict[str, dict[str, str]]) -> dict[str, Any]:
    passed = all(check.get("status") == "pass" for check in checks.values())
    return {
        "status": "pass" if passed else "fail",
        "checked_at_epoch": int(time.time()),
        "checks": checks,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_STATUS)
    parser.add_argument("--json", action="store_true", help="Print sanitized JSON status.")
    parser.add_argument(
        "--mock-pass",
        action="store_true",
        help="Write a deterministic passing status without external calls for local tests.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.mock_pass:
        checks = {
            "github": {"status": "pass", "message": "mock pass"},
            "notion": {"status": "pass", "message": "mock pass"},
            "discord": {"status": "pass", "message": "mock pass"},
        }
    else:
        checks = {
            "github": check_github(),
            "notion": check_notion(),
            "discord": check_discord(),
        }
    status = build_status(checks)
    args.output.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(status, indent=2))
    else:
        for name, check in checks.items():
            print(f"{check['status'].upper()} {name}: {check['message']}")
        print(f"canary: {status['status'].upper()}")
    return 0 if status["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
