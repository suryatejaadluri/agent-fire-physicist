from __future__ import annotations

import json
import socket
from datetime import datetime, timezone
from pathlib import Path

import pytest

from src.agent.sealed_replay import (
    CandidateArtifact,
    ReplayMismatchError,
    SealedInputError,
    SealedInputStore,
    SealedRunConfig,
    SealingError,
    execute_sealed_run,
    seal_run_inputs,
)


CAMP_STEP = datetime(2018, 11, 8, 16, 0, tzinfo=timezone.utc)
PRE_FIRE = datetime(2018, 11, 7, 23, 59, tzinfo=timezone.utc)
POST_FIRE = datetime(2018, 12, 1, 0, 0, tzinfo=timezone.utc)


def _config(run_id: str = "camp-fire-smoke") -> SealedRunConfig:
    return SealedRunConfig(
        run_id=run_id,
        time_step=CAMP_STEP,
        model_id="offline-smoke-model",
        temperature=0.0,
        prompts={"system": "Use only sealed Camp Fire payloads."},
    )


def _payload(path: Path, building_id: str = "camp-fire-building-001") -> Path:
    data = {
        "building_id": building_id,
        "fire_event": {"name": "Camp Fire", "start_date": "2018-11-08"},
        "tool_outputs": {
            "exposure": {"distance_to_perimeter_m": 42.0},
            "wind": {"wind_speed_kmh": 52.0},
        },
        "v12_prior": {
            "probability_after_gates": 0.62,
            "predicted_outcome": "destroyed",
        },
    }
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _runner(payload: dict, store: SealedInputStore, config: SealedRunConfig) -> dict:
    assert store.root.name == "payloads"
    return {
        "output": {
            "building_id": payload["building_id"],
            "model_id": config.model_id,
            "risk": payload["v12_prior"]["probability_after_gates"],
        },
        "tool_logs": [
            {
                "tool_name": "exposure",
                "arguments": {"building_id": payload["building_id"]},
                "result": payload["tool_outputs"]["exposure"],
            }
        ],
    }


def test_camp_fire_sealer_rejects_planted_post_fire_artifact(tmp_path: Path) -> None:
    valid = _payload(tmp_path / "pre_fire_payload.json")
    planted = tmp_path / "post_fire_dins_payload.json"
    planted.write_text(
        json.dumps(
            {
                "building_id": "camp-fire-building-001",
                "dins": {"damage": "Destroyed", "roof": "Asphalt"},
            }
        ),
        encoding="utf-8",
    )

    artifacts = [
        CandidateArtifact("valid-pre-fire", valid, PRE_FIRE, PRE_FIRE),
        CandidateArtifact("planted-post-fire", planted, POST_FIRE, POST_FIRE),
    ]

    with pytest.raises(SealingError, match="planted-post-fire.*later than time-step"):
        seal_run_inputs(artifacts, _config(), tmp_path / "sealed")


def test_camp_fire_sealer_accepts_valid_pre_fire_set(tmp_path: Path) -> None:
    source = _payload(tmp_path / "pre_fire_payload.json")

    manifest_path = seal_run_inputs(
        [CandidateArtifact("valid-pre-fire", source, PRE_FIRE, PRE_FIRE)],
        _config(),
        tmp_path / "sealed",
    )

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["run_id"] == "camp-fire-smoke"
    assert manifest["time_step"] == CAMP_STEP.isoformat()
    assert manifest["model_id"] == "offline-smoke-model"
    assert manifest["temperature"] == 0.0
    assert len(manifest["artifacts"]) == 1
    sealed_rel = manifest["artifacts"][0]["sealed_path"]
    assert sealed_rel.startswith("payloads/")
    assert (tmp_path / "sealed" / sealed_rel).exists()
    assert len(manifest["artifacts"][0]["sha256"]) == 64
    assert "config_hash" in manifest
    assert "prompt_hashes" in manifest


def test_runtime_store_blocks_path_escape(tmp_path: Path) -> None:
    sealed = tmp_path / "sealed" / "payloads"
    sealed.mkdir(parents=True)
    (sealed / "payload.json").write_text("{}", encoding="utf-8")
    store = SealedInputStore(sealed)

    assert store.read_json("payload.json") == {}
    with pytest.raises(SealedInputError, match="escapes sealed payload dir"):
        store.read_json("../payload.json")


def test_same_run_id_replay_reproduces_or_fails_loudly(tmp_path: Path) -> None:
    source = _payload(tmp_path / "pre_fire_payload.json")
    config = _config(run_id="replay-check")
    seal_run_inputs(
        [CandidateArtifact("valid-pre-fire", source, PRE_FIRE, PRE_FIRE)],
        config,
        tmp_path / "sealed",
    )

    first_receipt = execute_sealed_run(tmp_path / "sealed", config, _runner)
    assert first_receipt.exists()
    second_receipt = execute_sealed_run(tmp_path / "sealed", config, _runner)
    assert second_receipt == first_receipt

    def changed_runner(payload: dict, store: SealedInputStore, config: SealedRunConfig) -> dict:
        result = _runner(payload, store, config)
        result["output"]["risk"] = 0.12
        return result

    with pytest.raises(ReplayMismatchError, match="outputs_hash"):
        execute_sealed_run(tmp_path / "sealed", config, changed_runner)


def test_sealed_replay_blocks_runtime_network_access(tmp_path: Path) -> None:
    source = _payload(tmp_path / "pre_fire_payload.json")
    config = _config(run_id="network-block")
    seal_run_inputs(
        [CandidateArtifact("valid-pre-fire", source, PRE_FIRE, PRE_FIRE)],
        config,
        tmp_path / "sealed",
    )

    def network_runner(payload: dict, store: SealedInputStore, config: SealedRunConfig) -> dict:
        socket.create_connection(("example.com", 80), timeout=0.01)
        return {"output": payload, "tool_logs": []}

    with pytest.raises(SealedInputError, match="network access is disabled"):
        execute_sealed_run(tmp_path / "sealed", config, network_runner)


def test_execute_sealed_run_rejects_tampered_payload_byte_before_receipt(tmp_path: Path) -> None:
    source = _payload(tmp_path / "pre_fire_payload.json")
    config = _config(run_id="tamper-check")
    seal_run_inputs(
        [CandidateArtifact("valid-pre-fire", source, PRE_FIRE, PRE_FIRE)],
        config,
        tmp_path / "sealed",
    )

    sealed_payload = tmp_path / "sealed" / "payloads" / "valid-pre-fire.json"
    with sealed_payload.open("ab") as f:
        f.write(b"\n")

    def runner_should_not_execute(
        payload: dict,
        store: SealedInputStore,
        config: SealedRunConfig,
    ) -> dict:
        pytest.fail("tampered sealed payload reached the runner")

    with pytest.raises(SealedInputError, match="hash mismatch|tamper"):
        execute_sealed_run(tmp_path / "sealed", config, runner_should_not_execute)

    assert not (tmp_path / "sealed" / "run_receipt.json").exists()
