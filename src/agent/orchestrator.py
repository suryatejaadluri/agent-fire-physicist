"""Leak-free R4 Fire Physicist orchestrator."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
import numpy as np

from src.agent.payloads import build_payloads, find_forbidden_payload_keys
from src.agent.system_prompt import SYSTEM_PROMPT
from src.validation.metrics import precision_at_k

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL = "openai/gpt-5.5"
DEFAULT_BASE_URL = "https://api.openai.com/v1"
R4_MANIFEST = PROJECT_ROOT / "data" / "MANIFEST-r4.sha256"


class AgentRuntimeError(RuntimeError):
    """Raised when live agent execution is unavailable or invalid."""


def _json_dumps(obj: Any) -> str:
    return json.dumps(obj, indent=2, sort_keys=True, default=str)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_r4_inputs(manifest: Path = R4_MANIFEST) -> str:
    """Verify the R4 product inputs against the locked manifest at run start.

    R4 receipts are only re-derivable if the exact input bytes are pinned, so
    the harness checks every product input against ``data/MANIFEST-r4.sha256``
    before doing any work.

    Returns:
        "verified" -- every manifest input is present and its sha256 matches.
        "skipped"  -- the manifest or its inputs are absent in this checkout
                      (e.g. a data-less CI runner), or the skip env var is set.

    Raises:
        AgentRuntimeError -- an input is present but its hash does not match, so
        the run must not proceed and emit a receipt over drifted inputs.

    Set ``R4_SKIP_MANIFEST_VERIFY=1`` to force-skip. This mirrors the report-only
    posture of the GitHub CI workflows: the data-less runner skips, while the
    full hash gate runs on the Mac Mini review gate.
    """
    if os.environ.get("R4_SKIP_MANIFEST_VERIFY") == "1":
        print("R4 manifest verification skipped (R4_SKIP_MANIFEST_VERIFY=1)")
        return "skipped"
    if not manifest.exists():
        print(f"R4 manifest verification skipped: {manifest.name} absent")
        return "skipped"

    from scripts.acquire_verify import parse_manifest, sha256_file

    entries = parse_manifest(manifest)
    missing = [entry.path for entry in entries if not entry.absolute_path.exists()]
    if missing:
        print(
            "R4 manifest verification skipped: "
            f"{len(missing)}/{len(entries)} product input(s) absent in this checkout"
        )
        return "skipped"

    mismatched = [
        entry.path for entry in entries if sha256_file(entry.absolute_path) != entry.sha256
    ]
    if mismatched:
        raise AgentRuntimeError(
            "R4 product inputs failed manifest verification (hash mismatch): "
            + ", ".join(mismatched)
        )
    print(f"R4 manifest verified: {len(entries)} product inputs match {manifest.name}")
    return "verified"


def _git_commit() -> str | None:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=PROJECT_ROOT,
            text=True,
        ).strip()
    except Exception:
        return None


def _extract_json(text: str) -> dict[str, Any]:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}") + 1
        if start >= 0 and end > start:
            return json.loads(text[start:end])
    raise AgentRuntimeError("Model response did not contain parseable JSON")


def _normalize_judgment(raw: dict[str, Any], prior_probability: float) -> dict[str, Any]:
    probability = raw.get("damage_probability", raw.get("risk_score", prior_probability))
    try:
        probability = float(probability)
    except (TypeError, ValueError):
        probability = prior_probability
    probability = min(1.0, max(0.0, probability))
    predicted = raw.get("predicted_outcome") or ("destroyed" if probability >= 0.5 else "survived")
    if predicted not in {"destroyed", "survived"}:
        predicted = "destroyed" if probability >= 0.5 else "survived"
    return {
        "damage_probability": round(probability, 4),
        "predicted_outcome": predicted,
        "confidence": raw.get("confidence", "low"),
        "reasoning": raw.get("reasoning", ""),
        "key_factors": raw.get("key_factors", []),
        "applied_gates": raw.get("applied_gates", []),
        "uncertainty": raw.get("uncertainty", ""),
    }


def call_openai_agent(
    payload: dict[str, Any],
    model: str,
    temperature: float,
    base_url: str,
    api_key: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Call an OpenAI-compatible chat completions endpoint."""
    if not api_key:
        raise AgentRuntimeError("OPENAI_API_KEY is not set")

    prior_probability = float(payload["v12_prior"]["probability_after_gates"])
    user_content = (
        "Assess this leak-free building payload. Return only the required JSON.\n\n"
        + _json_dumps(payload)
    )
    request_body = {
        "model": model,
        "temperature": temperature,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
    }

    started = time.time()
    with httpx.Client(timeout=120.0) as client:
        response = client.post(
            base_url.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json=request_body,
        )
    elapsed = time.time() - started
    if response.status_code >= 400:
        raise AgentRuntimeError(
            f"OpenAI-compatible endpoint returned HTTP {response.status_code}: "
            f"{response.text[:500]}"
        )

    response_json = response.json()
    content = response_json["choices"][0]["message"]["content"]
    judgment = _normalize_judgment(_extract_json(content), prior_probability)
    metadata = {
        "requested_model": model,
        "actual_model": response_json.get("model"),
        "temperature": temperature,
        "usage": response_json.get("usage", {}),
        "elapsed_seconds": round(elapsed, 3),
        "base_url": base_url,
    }
    return judgment, metadata


def write_trace(
    trace_dir: Path,
    run_name: str,
    payload: dict[str, Any],
    judgment: dict[str, Any],
    model_metadata: dict[str, Any],
) -> Path:
    trace_dir.mkdir(parents=True, exist_ok=True)
    trace = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "run_name": run_name,
        "building_id": payload["building_id"],
        "input_fingerprint": payload["input_fingerprint"],
        "tools_called": list(payload["tool_outputs"].keys()),
        "tool_returns": payload["tool_outputs"],
        "v12_prior": payload["v12_prior"],
        "reasoning": judgment.get("reasoning", ""),
        "final_judgment": judgment,
        "model_metadata": model_metadata,
        "payload": payload,
    }
    path = trace_dir / f"{run_name}_{payload['source_row_index']:03d}_{payload['building_id']}.json"
    path.write_text(_json_dumps(trace) + "\n", encoding="utf-8")
    return path


def load_ground_truth_150(path: Path) -> dict[int, int]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {int(k): int(v["destroyed"]) for k, v in raw.items()}


def load_ground_truth_from_csv(path: Path) -> dict[int, int]:
    import pandas as pd

    df = pd.read_csv(path)
    if "damage" not in df.columns:
        return {}
    return {
        int(i): 1 if "destroy" in str(row["damage"]).lower() else 0
        for i, row in df.iterrows()
    }


def compute_auc(labels: list[int], scores: list[float]) -> float | None:
    if len(set(labels)) < 2:
        return None
    from sklearn.metrics import roc_auc_score

    return float(roc_auc_score(labels, scores))


def evaluate_predictions(
    payloads: list[dict[str, Any]],
    judgments: list[dict[str, Any]],
    ground_truth: dict[int, int],
) -> dict[str, Any]:
    rows = []
    labels = []
    scores = []
    for payload, judgment in zip(payloads, judgments):
        idx = int(payload["source_row_index"])
        if idx not in ground_truth:
            continue
        gt = ground_truth[idx]
        score = float(judgment["damage_probability"])
        pred = 1 if score >= 0.5 else 0
        rows.append(
            {
                "source_row_index": idx,
                "building_id": payload["building_id"],
                "ground_truth_destroyed": gt,
                "damage_probability": score,
                "predicted_destroyed": pred,
                "correct": pred == gt,
            }
        )
        labels.append(gt)
        scores.append(score)

    metrics: dict[str, Any] = {
        "n": len(rows),
        "per_building": rows,
        "accuracy_at_0.5": (
            sum(1 for row in rows if row["correct"]) / len(rows) if rows else None
        ),
        "auc": compute_auc(labels, scores) if rows else None,
    }
    if rows:
        p20 = precision_at_k(np.asarray(scores), np.asarray(labels), k_percentages=[20])[20]
        metrics["p_at_20"] = p20
    return metrics


def trace_manifest(trace_paths: list[Path]) -> list[dict[str, Any]]:
    return [
        {
            "path": str(path.relative_to(PROJECT_ROOT)),
            "sha256": _sha256_file(path),
            "bytes": path.stat().st_size,
        }
        for path in trace_paths
    ]


def assert_payloads_leak_free(payloads: list[dict[str, Any]]) -> None:
    offenders = []
    for payload in payloads:
        offenders.extend(
            f"{payload.get('building_id')}:{path}"
            for path in find_forbidden_payload_keys(payload)
        )
    if offenders:
        raise AgentRuntimeError("Forbidden payload fields found: " + ", ".join(offenders[:20]))


def run_dataset(
    buildings_path: Path,
    run_name: str,
    trace_dir: Path,
    model: str,
    temperature: float,
    base_url: str,
    api_key: str,
    limit: int | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[Path], dict[str, Any]]:
    payloads = build_payloads(buildings_path, limit=limit)
    assert_payloads_leak_free(payloads)
    judgments: list[dict[str, Any]] = []
    traces: list[Path] = []
    model_metadata: dict[str, Any] = {"requested_model": model, "temperature": temperature}

    for payload in payloads:
        judgment, model_metadata = call_openai_agent(
            payload=payload,
            model=model,
            temperature=temperature,
            base_url=base_url,
            api_key=api_key,
        )
        judgments.append(judgment)
        traces.append(write_trace(trace_dir, run_name, payload, judgment, model_metadata))

    return payloads, judgments, traces, model_metadata


def write_receipt(
    path: Path,
    status: str,
    model: str,
    temperature: float,
    data_files: list[Path],
    trace_paths: list[Path],
    runs: dict[str, Any],
    model_metadata: dict[str, Any] | None = None,
    blocker: str | None = None,
    manifest_status: str | None = None,
) -> None:
    receipt = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "model": {
            "requested": model,
            "actual": (model_metadata or {}).get("actual_model"),
        },
        "temperature": temperature,
        "payload_generator_commit": _git_commit(),
        "input_manifest": {
            "manifest": str(R4_MANIFEST.relative_to(PROJECT_ROOT)),
            "status": manifest_status,
        },
        "data_hashes": {
            str(path.relative_to(PROJECT_ROOT)): _sha256_file(path)
            for path in data_files
            if path.exists()
        },
        "trace_manifest": trace_manifest(trace_paths),
        "computed_metrics": runs,
        "blocker": blocker,
    }
    path.write_text(_json_dumps(receipt) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--base-url", default=os.environ.get("OPENAI_BASE_URL", DEFAULT_BASE_URL))
    parser.add_argument("--trace-dir", type=Path, default=PROJECT_ROOT / "traces")
    parser.add_argument("--receipt", type=Path, default=PROJECT_ROOT / "agent_validation_receipt.json")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument(
        "--payloads-only",
        action="store_true",
        help="Generate and leak-check payloads without live model calls.",
    )
    parser.add_argument(
        "--skip-manifest-verify",
        action="store_true",
        help="Skip the run-start R4 input manifest verification (CI / data-less runner).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.skip_manifest_verify:
        os.environ["R4_SKIP_MANIFEST_VERIFY"] = "1"
    manifest_status = verify_r4_inputs()
    api_key = os.environ.get("OPENAI_API_KEY", "")
    data_10 = PROJECT_ROOT / "data/test_buildings_10.csv"
    data_150 = PROJECT_ROOT / "data/test_buildings_150.csv"
    gt_150_path = PROJECT_ROOT / "data/ground_truth_150.json"

    if args.payloads_only:
        payloads = build_payloads(data_10, limit=args.limit)
        assert_payloads_leak_free(payloads)
        print(f"Generated {len(payloads)} leak-free payloads")
        return 0

    all_traces: list[Path] = []
    runs: dict[str, Any] = {}
    model_metadata: dict[str, Any] | None = None

    try:
        payloads_10, judgments_10, traces_10, model_metadata = run_dataset(
            data_10,
            "edge10",
            args.trace_dir,
            args.model,
            args.temperature,
            args.base_url,
            api_key,
            limit=args.limit,
        )
        all_traces.extend(traces_10)
        runs["edge10"] = evaluate_predictions(
            payloads_10,
            judgments_10,
            load_ground_truth_from_csv(data_10),
        )

        payloads_150, judgments_150, traces_150, model_metadata = run_dataset(
            data_150,
            "validation150",
            args.trace_dir,
            args.model,
            args.temperature,
            args.base_url,
            api_key,
            limit=args.limit,
        )
        all_traces.extend(traces_150)
        runs["validation150"] = evaluate_predictions(
            payloads_150,
            judgments_150,
            load_ground_truth_150(gt_150_path),
        )
    except AgentRuntimeError as exc:
        write_receipt(
            args.receipt,
            "blocked",
            args.model,
            args.temperature,
            [data_10, data_150, gt_150_path],
            all_traces,
            runs,
            model_metadata=model_metadata,
            blocker=str(exc),
            manifest_status=manifest_status,
        )
        print(f"AGENT VALIDATION BLOCKED: {exc}", file=sys.stderr)
        return 2

    write_receipt(
        args.receipt,
        "complete",
        args.model,
        args.temperature,
        [data_10, data_150, gt_150_path],
        all_traces,
        runs,
        model_metadata=model_metadata,
        manifest_status=manifest_status,
    )
    print(_json_dumps(runs))
    print(f"Receipt written to {args.receipt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
