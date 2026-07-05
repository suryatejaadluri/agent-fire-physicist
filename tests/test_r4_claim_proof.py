from __future__ import annotations

from scripts.build_r4_claim_proof import build_pr_body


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
    assert "$0.030000" in body
    assert "0.820" not in body
