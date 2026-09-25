"""File persistence for a Research Run and its immutable Scenario Snapshot."""

import json
import os
import shutil
import tempfile
from pathlib import Path, PureWindowsPath
from typing import Any

from market_discovery.validation.schema_validator import validate_against_schema


class RunStore:
    """Store one Research Run and Scenario Snapshot in each run directory."""

    def __init__(self, runs_root: Path | str, schemas_root: Path | str) -> None:
        self.runs_root = Path(runs_root)
        self.schemas_root = Path(schemas_root)

    def create_run(
        self, research_run: dict[str, Any], scenario_snapshot: dict[str, Any]
    ) -> Path:
        validate_against_schema(research_run, "research_run.schema.json", self.schemas_root)
        validate_against_schema(scenario_snapshot, "scenario_snapshot.schema.json", self.schemas_root)
        if research_run["scenario_snapshot_id"] != scenario_snapshot["scenario_snapshot_id"]:
            raise ValueError("research_run.scenario_snapshot_id does not match scenario_snapshot.scenario_snapshot_id")

        run_dir = self._run_dir(research_run["research_run_id"])
        if run_dir.exists():
            raise FileExistsError(f"Research Run already exists: {run_dir}")

        self.runs_root.mkdir(parents=True, exist_ok=True)
        try:
            run_dir.mkdir(exist_ok=False)
        except FileExistsError as exc:
            raise FileExistsError(f"Research Run already exists: {run_dir}") from exc

        try:
            input_dir = run_dir / "00_input"
            input_dir.mkdir()
            _atomic_write_json(run_dir / "research_run.json", research_run)
            _atomic_write_json(input_dir / "scenario_snapshot.json", scenario_snapshot)
        except Exception:
            shutil.rmtree(run_dir)
            raise
        return run_dir

    def load_research_run(self, research_run_id: str) -> dict[str, Any]:
        path = self._run_dir(research_run_id) / "research_run.json"
        document = _read_json(path)
        validate_against_schema(document, "research_run.schema.json", self.schemas_root)
        return document

    def load_scenario_snapshot(self, research_run_id: str) -> dict[str, Any]:
        path = self._run_dir(research_run_id) / "00_input" / "scenario_snapshot.json"
        document = _read_json(path)
        validate_against_schema(document, "scenario_snapshot.schema.json", self.schemas_root)
        return document

    def save_research_run(self, research_run_id: str, research_run: dict[str, Any]) -> None:
        validate_against_schema(research_run, "research_run.schema.json", self.schemas_root)
        run_dir = self._run_dir(research_run_id)
        if research_run["research_run_id"] != research_run_id:
            raise ValueError("research_run.research_run_id does not match the target directory")
        path = run_dir / "research_run.json"
        if not path.is_file():
            raise FileNotFoundError(f"Research Run file not found: {path}")
        _atomic_write_json(path, research_run)

    def _run_dir(self, research_run_id: str) -> Path:
        if (
            not isinstance(research_run_id, str)
            or not research_run_id
            or research_run_id == "."
            or ".." in research_run_id
            or "/" in research_run_id
            or "\\" in research_run_id
            or Path(research_run_id).is_absolute()
            or PureWindowsPath(research_run_id).drive
        ):
            raise ValueError(f"Unsafe research_run_id: {research_run_id!r}")
        return self.runs_root / research_run_id


def _atomic_write_json(path: Path, document: dict[str, Any]) -> None:
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=path.parent,
            prefix=f".{path.name}.", suffix=".tmp", delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            json.dump(document, temporary_file, ensure_ascii=False, indent=2)
            temporary_file.write("\n")
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def _read_json(path: Path) -> dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8") as stored_file:
            return json.load(stored_file)
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Run Store file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in Run Store file {path}: {exc}") from exc
