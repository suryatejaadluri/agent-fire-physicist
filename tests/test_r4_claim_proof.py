from __future__ import annotations

import hashlib
import json

import pytest

from scripts.build_r4_claim_proof import (
    PROJECT_ROOT,
    build_ledger,
    build_pr_body,
    derive_metrics_from_traces,
    normalize_project_path,
    receipt_paths,
    sha256_file,
)


def _metrics(scores: list[tuple[bool, float]], auc: float) -> dict[str, object]:
    return {
        "n": len(scores),
        "auc": auc,
        "p_at_20": {"precision": 0.5},
        "per_building": [
            {"correct": correct, "damage_probability": score} for correct, score in scores
        ],
    }


def _write_json(path, payload: dict[str, object]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload) + "\n", encoding="utf-8")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _trace(building_id: str, source_row_index: int, score: float) -> dict[str, object]:
    return {
        "building_id": building_id,
        "payload_visible_to_agent": {"source_row_index": source_row_index},
        "final_judgment": {"damage_probability": score},
        "model_metadata": {
            "requested_model": "test-model",
            "prompt_sha256": "prompt-hash",
            "tool_calls": [
                {"tool_name": "get_fire_zone", "result": {"fire_zone": 1}},
            ],
        },
    }


def test_trace_metric_derivation_requires_committed_trace_files(tmp_path) -> None:
    receipt = {
        "trace_manifest": [
            {
                "path": "missing_trace.json",
                "sha256": "deadbeef",
                "bytes": 1,
            }
        ]
    }

    with pytest.raises(FileNotFoundError):
        derive_metrics_from_traces(
            receipt,
            "labels.csv",
            root=tmp_path,
            label_sources={
                "labels.csv": {
                    0: {
                        "building_id": "a",
                        "ground_truth_destroyed": 1,
                        "source_row_index": 0,
                    }
                }
            },
            label_source_shas={"labels.csv": "label-sha"},
        )


def test_trace_metric_derivation_rebuilds_metrics_from_trace_json(tmp_path) -> None:
    first = tmp_path / "traces" / "run_000_a.json"
    second = tmp_path / "traces" / "run_001_b.json"
    first_sha = _write_json(first, _trace("a", 0, 0.9))
    second_sha = _write_json(second, _trace("b", 1, 0.1))

    receipt = {
        "trace_manifest": [
            {
                "path": "traces/run_000_a.json",
                "sha256": first_sha,
                "bytes": first.stat().st_size,
            },
            {
                "path": "traces/run_001_b.json",
                "sha256": second_sha,
                "bytes": second.stat().st_size,
            },
        ]
    }

    metrics = derive_metrics_from_traces(
        receipt,
        "labels.csv",
        root=tmp_path,
        label_sources={
            "labels.csv": {
                0: {"building_id": "a", "ground_truth_destroyed": 1, "source_row_index": 0},
                1: {"building_id": "b", "ground_truth_destroyed": 0, "source_row_index": 1},
            }
        },
        label_source_shas={"labels.csv": "label-sha"},
    )

    assert metrics["n"] == 2
    assert metrics["auc"] == 1.0
    assert metrics["accuracy_at_0.5"] == 1.0
    assert metrics["p_at_20"] == {"precision": 1.0, "count": 1, "destroyed": 1}
    assert metrics["per_building"][0]["trace_sha256"] == first_sha
    assert metrics["per_building"][0]["tool_values_used"] == [
        {"tool_name": "get_fire_zone", "result": {"fire_zone": 1}},
    ]


def test_r4_receipt_trace_manifests_have_artifacts_with_matching_hashes() -> None:
    checked = 0
    for receipt_path in receipt_paths().values():
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        for item in receipt.get("trace_manifest", []):
            trace_path = PROJECT_ROOT / normalize_project_path(str(item["path"]))
            assert trace_path.exists(), trace_path
            assert sha256_file(trace_path) == item["sha256"]
            assert trace_path.stat().st_size == item["bytes"]
            checked += 1

    assert checked > 0


def test_r4_claim_proof_renders_values_from_receipts() -> None:
    data = {
        "gpt_holdout": {
            "run_config": {"config_sha256": "receipt-config", "prompt_version": "receipt-prompt"},
            "computed_metrics": {
                "edge10": _metrics([(True, 0.8), (False, 0.2)], 0.25),
                "validation150": _metrics([(True, 0.9), (True, 0.7)], 0.75),
            },
            "trace_manifest": [{"path": "validation150_000_a.json"}],
        },
        "gpt_dev": {
            "run_config": {"config_sha256": "receipt-config", "prompt_version": "receipt-prompt"},
            "computed_metrics": {"edge10": _metrics([(True, 0.8)], 0.5)},
        },
        "qwen_dev": {
            "metrics": _metrics([(False, 0.1), (False, 0.2)], 0.125),
            "cost": {"cost_per_building_usd": 0.01},
        },
        "qwen_holdout": {
            "metrics": _metrics([(True, 0.8), (True, 0.6), (False, 0.4)], 0.8125),
            "cost": {"cost_per_building_usd": 0.04},
            "trace_manifest": [{"path": "validation150_qwen_000_a.json"}],
        },
        "deepseek_dev": {
            "metrics": _metrics([(True, 0.9), (False, 0.1)], 0.625),
            "cost": {"cost_per_building_usd": 0.02},
        },
        "deepseek_holdout": {
            "metrics": _metrics([(True, 0.9), (True, 0.7)], 0.875),
            "cost": {"cost_per_building_usd": 0.03},
            "trace_manifest": [{"path": "validation150_deepseek_000_a.json"}],
        },
    }

    body = build_pr_body(data)

    assert "receipt-config" in body
    assert "1/2" in body
    assert "0.2500" in body
    assert "0.7500" in body
    assert "0.8125" in body
    assert "$0.040000" in body
    assert "$0.030000" in body
    assert "0.820" not in body


def test_r4_claim_proof_renders_v2_sections_from_receipts() -> None:
    data = {
        "gpt_dev": {
            "run_config": {"config_sha256": "receipt-config", "prompt_version": "receipt-prompt"},
            "computed_metrics": {"edge10": _metrics([(True, 0.8), (True, 0.7)], 0.8)},
        },
        "gpt_holdout": {
            "run_config": {"config_sha256": "receipt-config", "prompt_version": "receipt-prompt"},
            "computed_metrics": {
                "edge10": _metrics([(True, 0.8), (True, 0.7)], 0.8),
                "validation150": _metrics([(True, 0.8), (False, 0.7)], 0.7),
            },
            "trace_manifest": [{"path": "validation150_000_a.json"}],
        },
        "qwen_dev": {
            "metrics": _metrics([(False, 0.1), (False, 0.2)], 0.125),
            "cost": {"cost_per_building_usd": 0.01},
        },
        "qwen_holdout": {
            "metrics": _metrics([(True, 0.8), (True, 0.6), (False, 0.4)], 0.8125),
            "cost": {"cost_per_building_usd": 0.04},
            "trace_manifest": [{"path": "validation150_qwen_000_a.json"}],
        },
        "deepseek_dev": {
            "metrics": _metrics([(True, 0.9), (False, 0.1)], 0.625),
            "cost": {"cost_per_building_usd": 0.02},
        },
        "deepseek_holdout": {
            "metrics": _metrics([(True, 0.9), (True, 0.7)], 0.875),
            "cost": {"cost_per_building_usd": 0.03},
            "trace_manifest": [{"path": "validation150_deepseek_000_a.json"}],
        },
        "round1_gate_matrix": {
            "harness_variant": "round1_gate_matrix",
            "variant_design": {"rationale": "gate receipt rationale"},
            "metrics": _metrics([(True, 0.8), (False, 0.2)], 0.55),
            "cost": {"cost_per_building_usd": 0.05},
        },
        "round1_counterevidence": {
            "harness_variant": "round1_counterevidence",
            "variant_design": {"rationale": "counter receipt rationale"},
            "metrics": _metrics([(False, 0.8), (False, 0.2)], 0.45),
            "cost": {"cost_per_building_usd": 0.06},
        },
        "round1_cascade_first": {
            "harness_variant": "round1_cascade_first",
            "variant_design": {"rationale": "cascade receipt rationale"},
            "metrics": _metrics([(False, 0.8), (True, 0.2)], 0.35),
            "cost": {"cost_per_building_usd": 0.07},
        },
        "aux_draw": {
            "aux30_count": 2,
            "random_seed_int": 123,
            "aux30_building_ids_in_draw_order": ["A", "B"],
        },
        "round2_frozen_aux30": {
            "metrics": _metrics([(True, 0.8), (False, 0.2)], 0.5),
            "cost": {"cost_per_building_usd": 0.08},
        },
        "round2_calibrated_gates": {
            "harness_variant": "round2_calibrated_gates",
            "variant_design": {"label": "calibrated from receipt"},
            "metrics": {
                **_metrics(
                    [(True, 0.9), (True, 0.8), (False, 0.7), (True, 0.6)],
                    0.91,
                ),
                "per_building": [
                    {"source_row_index": 0, "correct": True},
                    {"source_row_index": 1, "correct": True},
                    {"source_row_index": 2, "correct": False},
                    {"source_row_index": 3, "correct": True},
                ],
            },
            "cost": {"cost_per_building_usd": 0.09},
        },
        "round2_structured_uncertainty": {
            "harness_variant": "round2_structured_uncertainty",
            "variant_design": {"label": "uncertainty from receipt"},
            "metrics": {
                **_metrics(
                    [(False, 0.9), (True, 0.8), (False, 0.7), (False, 0.6)],
                    0.81,
                ),
                "per_building": [
                    {"source_row_index": 0, "correct": False},
                    {"source_row_index": 1, "correct": True},
                    {"source_row_index": 2, "correct": False},
                    {"source_row_index": 3, "correct": False},
                ],
            },
            "cost": {"cost_per_building_usd": 0.1},
        },
        "round2_self_consistency": {
            "harness_variant": "round2_self_consistency",
            "variant_design": {"label": "self consistency from receipt"},
            "metrics": {
                **_metrics(
                    [(True, 0.9), (True, 0.8), (True, 0.7), (False, 0.6)],
                    0.71,
                ),
                "per_building": [
                    {"source_row_index": 0, "correct": True},
                    {"source_row_index": 1, "correct": True},
                    {"source_row_index": 2, "correct": True},
                    {"source_row_index": 3, "correct": False},
                ],
            },
            "cost": {"cost_per_building_usd": 0.11},
        },
        "round2_self_consistency_gpt": {
            "harness_variant": "round2_self_consistency",
            "variant_design": {"label": "self consistency from receipt"},
            "metrics": {
                **_metrics(
                    [(False, 0.9), (True, 0.8), (True, 0.7), (False, 0.6)],
                    0.61,
                ),
                "per_building": [
                    {"source_row_index": 0, "correct": False},
                    {"source_row_index": 1, "correct": True},
                    {"source_row_index": 2, "correct": True},
                    {"source_row_index": 3, "correct": False},
                ],
            },
            "cost": {"cost_per_building_usd": 0.0},
        },
    }

    ledger = build_ledger(data)

    assert "Qwen Holdout Completion" in ledger
    assert "Iteration Directive v2 Round 1" in ledger
    assert "Iteration Directive v2 Round 2" in ledger
    assert "Final Verdict" in ledger
    assert "0.8125" in ledger
    assert "gate receipt rationale" in ledger
    assert "calibrated from receipt" in ledger
    assert "123" in ledger
