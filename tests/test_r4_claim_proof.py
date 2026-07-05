from __future__ import annotations

from scripts.build_r4_claim_proof import build_ledger, build_pr_body


def _metrics(scores: list[tuple[bool, float]], auc: float) -> dict[str, object]:
    return {
        "n": len(scores),
        "auc": auc,
        "p_at_20": {"precision": 0.5},
        "per_building": [
            {"correct": correct, "damage_probability": score} for correct, score in scores
        ],
    }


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
