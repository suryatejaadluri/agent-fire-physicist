from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.agent.orchestrator import (
    AgentRuntimeError,
    load_existing_trace,
    run_payloads,
    validate_existing_trace_prompt,
)


def _write_trace(path: Path, **overrides: object) -> Path:
    trace = {
        "run_name": "edge10",
        "building_id": "207383",
        "input_fingerprint": "current-payload-fingerprint",
        "tool_call_count": 1,
        "cited_tool_result_markers": ["-5351.9", "true"],
        "final_judgment": {"building_id": "207383", "damage_probability": 0.77},
        "model_metadata": {
            "requested_model": "openai/gpt-5.5",
            "temperature_requested": 0.0,
            "tool_loop_mode": "evidence_pack",
            "model_turns": [{"prompt_sha256": "current-prompt"}],
        },
    }
    trace.update(overrides)
    path.write_text(json.dumps(trace), encoding="utf-8")
    return path


def test_resume_trace_contract_requires_real_tool_citation_and_final(tmp_path: Path) -> None:
    valid = _write_trace(tmp_path / "valid.json")
    assert load_existing_trace(valid)["final_judgment"]["building_id"] == "207383"

    zero_tools = _write_trace(tmp_path / "zero_tools.json", tool_call_count=0)
    with pytest.raises(AgentRuntimeError, match="zero tool calls"):
        load_existing_trace(zero_tools)

    uncited = _write_trace(tmp_path / "uncited.json", cited_tool_result_markers=[])
    with pytest.raises(AgentRuntimeError, match="lacks cited tool result markers"):
        load_existing_trace(uncited)

    no_final = _write_trace(tmp_path / "no_final.json", final_judgment={})
    with pytest.raises(AgentRuntimeError, match="lacks final judgment"):
        load_existing_trace(no_final)


def test_resume_trace_rejects_stale_input_fingerprint(tmp_path: Path) -> None:
    payload = {
        "source_row_index": 0,
        "building_id": "207383",
        "input_fingerprint": "current-payload-fingerprint",
    }
    _write_trace(
        tmp_path / "edge10_000_207383.json",
        input_fingerprint="stale-payload-fingerprint",
    )

    with pytest.raises(AgentRuntimeError, match="fingerprint|stale|current payload"):
        run_payloads(
            [payload],
            toolkit=object(),
            run_name="edge10",
            trace_dir=tmp_path,
            model="openai/gpt-5.5",
            temperature=0.0,
            provider="openclaw",
            resume_traces=True,
            tool_loop_mode="evidence_pack",
        )


def test_resume_trace_rejects_prompt_config_mismatch(tmp_path: Path) -> None:
    trace_path = _write_trace(tmp_path / "edge10_000_207383.json")
    trace = load_existing_trace(
        trace_path,
        expected_payload={
            "building_id": "207383",
            "input_fingerprint": "current-payload-fingerprint",
        },
        run_name="edge10",
        model="openai/gpt-5.5",
        temperature=0.0,
        tool_loop_mode="evidence_pack",
    )

    with pytest.raises(AgentRuntimeError, match="prompt/config hash mismatch"):
        validate_existing_trace_prompt(trace, trace_path, "different-current-prompt")
