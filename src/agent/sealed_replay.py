"""Sealed historical-fire replay infrastructure.

The sealer runs before an agent replay starts. It copies the exact time-valid
input artifacts into a sealed directory, hashes them, and writes a manifest.
The replay runner then reads only from that sealed directory and records enough
receipt data to reproduce or fail loudly for the same run_id.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import socket
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from src.features import find_forbidden_payload_keys


MANIFEST_NAME = "run_manifest.json"
RECEIPT_NAME = "run_receipt.json"


class SealingError(ValueError):
    """Raised when candidate inputs cannot be sealed for the requested time."""


class SealedInputError(RuntimeError):
    """Raised when runtime code asks for data outside the sealed directory."""


class ReplayMismatchError(RuntimeError):
    """Raised when a repeated run_id does not reproduce the prior receipt."""


@dataclass(frozen=True)
class CandidateArtifact:
    """One candidate input artifact with explicit time metadata."""

    artifact_id: str
    path: Path
    as_of: datetime
    available_at: datetime
    role: str = "payload"


@dataclass(frozen=True)
class SealedRunConfig:
    """Replay configuration that becomes part of the run receipt.

    Model, prompts, toolset, and temperature are config fields (ADR-001
    decision 7), so variant studies pin them here instead of editing harness
    code. ``toolset=None`` means "not pinned" and is excluded from the config
    hash, keeping every pre-existing manifest and receipt replayable.
    """

    run_id: str
    time_step: datetime
    model_id: str
    temperature: float = 0.0
    prompts: dict[str, str] | None = None
    runner: str = "sealed-shadow-run"
    toolset: tuple[str, ...] | None = None


def parse_timestamp(value: str | datetime) -> datetime:
    """Parse an ISO timestamp and normalize it to timezone-aware UTC."""
    if isinstance(value, datetime):
        dt = value
    else:
        text = value.replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def canonical_json(data: Any) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), default=_json_default)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def hash_json(data: Any) -> str:
    return sha256_bytes(canonical_json(data).encode("utf-8"))


class SealedInputStore:
    """Runtime view that only resolves files under the sealed payload directory."""

    def __init__(self, sealed_payload_dir: Path):
        self.root = sealed_payload_dir.resolve()

    def resolve(self, relative_path: str | Path) -> Path:
        candidate = (self.root / relative_path).resolve()
        if not _is_relative_to(candidate, self.root):
            raise SealedInputError(f"runtime input path escapes sealed payload dir: {relative_path}")
        if not candidate.exists():
            raise SealedInputError(f"sealed input does not exist: {relative_path}")
        return candidate

    def read_json(self, relative_path: str | Path) -> Any:
        return json.loads(self.resolve(relative_path).read_text(encoding="utf-8"))


class NetworkBlocker(AbstractContextManager["NetworkBlocker"]):
    """Best-effort guard against runtime data fetches during sealed replay."""

    def __enter__(self) -> "NetworkBlocker":
        self._original_socket = socket.socket

        class BlockedSocket(socket.socket):  # type: ignore[misc, valid-type]
            def connect(self, *args: Any, **kwargs: Any) -> Any:  # noqa: ANN401
                raise SealedInputError("network access is disabled during sealed replay")

            def connect_ex(self, *args: Any, **kwargs: Any) -> Any:  # noqa: ANN401
                raise SealedInputError("network access is disabled during sealed replay")

        socket.socket = BlockedSocket
        return self

    def __exit__(self, *exc_info: Any) -> bool:
        socket.socket = self._original_socket
        return False


AgentRunner = Callable[[dict[str, Any], SealedInputStore, SealedRunConfig], dict[str, Any]]


def load_candidate_manifest(path: Path, *, root: Path | None = None) -> list[CandidateArtifact]:
    """Load candidate artifacts from JSON.

    Expected shape:
      {"artifacts": [{"artifact_id": "...", "path": "...", "as_of": "...",
                      "available_at": "...", "role": "payload"}]}
    """
    raw = json.loads(path.read_text(encoding="utf-8"))
    artifact_rows = raw.get("artifacts")
    if not isinstance(artifact_rows, list):
        raise SealingError(f"{path} must contain an artifacts list")
    base = root or path.parent
    artifacts = []
    for idx, row in enumerate(artifact_rows):
        try:
            artifact_id = str(row["artifact_id"])
            artifact_path = Path(row["path"])
            as_of = parse_timestamp(row["as_of"])
            available_at = parse_timestamp(row["available_at"])
        except KeyError as exc:
            raise SealingError(f"{path}: artifact {idx} missing {exc.args[0]}") from exc
        if not artifact_path.is_absolute():
            artifact_path = base / artifact_path
        artifacts.append(
            CandidateArtifact(
                artifact_id=artifact_id,
                path=artifact_path,
                as_of=as_of,
                available_at=available_at,
                role=str(row.get("role", "payload")),
            )
        )
    return artifacts


def seal_run_inputs(
    artifacts: list[CandidateArtifact],
    config: SealedRunConfig,
    sealed_dir: Path,
) -> Path:
    """Materialize time-valid artifacts and write the sealed run manifest."""
    if not artifacts:
        raise SealingError("at least one input artifact is required")

    seen_ids: set[str] = set()
    for artifact in artifacts:
        _validate_artifact(artifact, config.time_step)
        if artifact.artifact_id in seen_ids:
            raise SealingError(f"duplicate artifact_id: {artifact.artifact_id}")
        seen_ids.add(artifact.artifact_id)

    payload_dir = sealed_dir / "payloads"
    if sealed_dir.exists():
        shutil.rmtree(sealed_dir)
    payload_dir.mkdir(parents=True)

    manifest_artifacts: list[dict[str, Any]] = []
    for artifact in artifacts:
        suffix = artifact.path.suffix or ".json"
        sealed_name = f"{_safe_name(artifact.artifact_id)}{suffix}"
        sealed_path = payload_dir / sealed_name
        shutil.copyfile(artifact.path, sealed_path)

        manifest_artifacts.append(
            {
                "artifact_id": artifact.artifact_id,
                "role": artifact.role,
                "sealed_path": str(Path("payloads") / sealed_name),
                "sha256": sha256_file(sealed_path),
                "bytes": sealed_path.stat().st_size,
                "as_of": artifact.as_of.isoformat(),
                "available_at": artifact.available_at.isoformat(),
                "source_name": artifact.path.name,
            }
        )

    manifest = {
        "schema": "sealed-shadow-run/v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "run_id": config.run_id,
        "time_step": config.time_step.isoformat(),
        "model_id": config.model_id,
        "temperature": config.temperature,
        "config_hash": config_hash(config),
        "prompt_hashes": {
            name: sha256_bytes(text.encode("utf-8"))
            for name, text in (config.prompts or {}).items()
        },
        "prompts": config.prompts or {},
        "artifacts": manifest_artifacts,
    }
    if config.toolset is not None:
        manifest["toolset"] = list(config.toolset)
    manifest_path = sealed_dir / MANIFEST_NAME
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest_path


def execute_sealed_run(
    sealed_dir: Path,
    config: SealedRunConfig,
    runner: AgentRunner,
    *,
    block_network: bool = True,
) -> Path:
    """Run an agent against sealed inputs and enforce replay receipt equality."""
    manifest_path = sealed_dir / MANIFEST_NAME
    if not manifest_path.exists():
        raise SealedInputError(f"missing sealed run manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("run_id") != config.run_id:
        raise ReplayMismatchError(
            f"manifest run_id {manifest.get('run_id')} does not match requested {config.run_id}"
        )
    if manifest.get("config_hash") != config_hash(config):
        raise ReplayMismatchError("requested config does not match sealed manifest config hash")

    store = SealedInputStore(sealed_dir / "payloads")
    outputs: list[dict[str, Any]] = []
    tool_logs: list[dict[str, Any]] = []

    context: AbstractContextManager[Any]
    context = NetworkBlocker() if block_network else _NullContext()
    executed_payload_hashes: list[dict[str, Any]] = []
    with context:
        for artifact in manifest["artifacts"]:
            if artifact["role"] != "payload":
                continue
            payload_path = store.resolve(_payload_relative_path(artifact["sealed_path"]))
            payload_sha256 = sha256_file(payload_path)
            if payload_sha256 != artifact["sha256"]:
                raise SealedInputError(
                    f"sealed payload hash mismatch for {artifact['artifact_id']}: "
                    f"manifest sha256 {artifact['sha256']} != executed sha256 {payload_sha256}; "
                    "sealed payload may be tampered"
                )
            executed_payload_hashes.append(
                {
                    "artifact_id": artifact["artifact_id"],
                    "sha256": payload_sha256,
                    "bytes": payload_path.stat().st_size,
                    "sealed_path": artifact["sealed_path"],
                }
            )
            payload = json.loads(payload_path.read_text(encoding="utf-8"))
            result = runner(payload, store, config)
            output = result.get("output", result)
            output_record = {
                "artifact_id": artifact["artifact_id"],
                "sealed_path": artifact["sealed_path"],
                "output": output,
                "output_hash": hash_json(output),
            }
            outputs.append(output_record)
            tool_logs.extend(
                {
                    "artifact_id": artifact["artifact_id"],
                    **entry,
                }
                for entry in result.get("tool_logs", [])
            )

    receipt = {
        "schema": "sealed-shadow-run-receipt/v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "run_id": config.run_id,
        "sealed_manifest_hash": sha256_file(manifest_path),
        "sealed_payload_hashes": executed_payload_hashes,
        "config_hash": manifest["config_hash"],
        "model_id": config.model_id,
        "temperature": config.temperature,
        "prompt_hashes": manifest["prompt_hashes"],
        "outputs": outputs,
        "outputs_hash": hash_json(outputs),
        "tool_logs": tool_logs,
        "tool_logs_hash": hash_json(tool_logs),
    }
    if config.toolset is not None:
        receipt["toolset"] = list(config.toolset)

    receipt_path = sealed_dir / RECEIPT_NAME
    if receipt_path.exists():
        previous = json.loads(receipt_path.read_text(encoding="utf-8"))
        _assert_receipt_reproduces(previous, receipt)
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return receipt_path


def config_hash(config: SealedRunConfig) -> str:
    hashed: dict[str, Any] = {
        "run_id": config.run_id,
        "time_step": config.time_step.isoformat(),
        "model_id": config.model_id,
        "temperature": config.temperature,
        "prompts": config.prompts or {},
        "runner": config.runner,
    }
    # Only a pinned toolset enters the hash; the None default hashes exactly as
    # before the field existed, so historical receipts still replay.
    if config.toolset is not None:
        hashed["toolset"] = list(config.toolset)
    return hash_json(hashed)


def _validate_artifact(artifact: CandidateArtifact, time_step: datetime) -> None:
    if artifact.as_of > time_step:
        raise SealingError(
            f"{artifact.artifact_id} as_of {artifact.as_of.isoformat()} is later than "
            f"time-step {time_step.isoformat()}"
        )
    if artifact.available_at > time_step:
        raise SealingError(
            f"{artifact.artifact_id} available_at {artifact.available_at.isoformat()} is later "
            f"than time-step {time_step.isoformat()}"
        )
    if not artifact.path.exists():
        raise SealingError(f"{artifact.artifact_id} source artifact missing: {artifact.path}")
    if artifact.role == "payload":
        _assert_payload_artifact_leak_free(artifact)


def _assert_payload_artifact_leak_free(artifact: CandidateArtifact) -> None:
    try:
        payload = json.loads(artifact.path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SealingError(f"{artifact.artifact_id} payload is not valid JSON") from exc
    offenders = find_forbidden_payload_keys(payload)
    if offenders:
        raise SealingError(
            f"{artifact.artifact_id} contains forbidden post-fire/leakage keys: "
            + ", ".join(offenders[:20])
        )


def _assert_receipt_reproduces(previous: dict[str, Any], current: dict[str, Any]) -> None:
    comparable_fields = (
        "run_id",
        "sealed_manifest_hash",
        "sealed_payload_hashes",
        "config_hash",
        "model_id",
        "temperature",
        "prompt_hashes",
        "outputs_hash",
        "tool_logs_hash",
    )
    mismatches = [
        field
        for field in comparable_fields
        if previous.get(field) != current.get(field)
    ]
    if mismatches:
        raise ReplayMismatchError(
            "sealed replay did not reproduce previous receipt fields: "
            + ", ".join(mismatches)
        )


def _payload_relative_path(sealed_path: str) -> Path:
    path = Path(sealed_path)
    if len(path.parts) >= 2 and path.parts[0] == "payloads":
        return Path(*path.parts[1:])
    return path


def _safe_name(value: str) -> str:
    return "".join(ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in value)


def _is_relative_to(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _json_default(value: Any) -> str:
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


class _NullContext(AbstractContextManager[None]):
    def __enter__(self) -> None:
        return None

    def __exit__(self, *exc_info: Any) -> bool:
        return False
