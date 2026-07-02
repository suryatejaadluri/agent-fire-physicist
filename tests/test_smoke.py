from pathlib import Path
import tomllib


ROOT = Path(__file__).resolve().parents[1]


def test_requirements_lock_exists_and_is_non_empty() -> None:
    requirements_lock = ROOT / "requirements.lock"

    assert requirements_lock.exists()
    assert requirements_lock.read_text(encoding="utf-8").strip()


def test_pyproject_toml_parses() -> None:
    pyproject = ROOT / "pyproject.toml"

    tomllib.loads(pyproject.read_text(encoding="utf-8"))


def test_readme_names_fire_physicist() -> None:
    readme = ROOT / "README.md"

    assert "Fire Physicist" in readme.read_text(encoding="utf-8")
