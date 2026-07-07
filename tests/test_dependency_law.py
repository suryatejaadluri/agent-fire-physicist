"""Machine enforcement of the ADR-001 one-way dependency law (decision 4).

The law: experiments/ -> src/ -> nothing. Experiments may import the spine
(src/, gate-entrypoint scripts/); the spine imports no leaf; experiments never
import each other, directly or via a sys.path insertion of a sibling dir.

Detection is AST-only (no module is executed). Two import shapes are resolved:

* dotted imports (``import src.config`` / ``from scripts.x import y``) — the
  first segment names the zone;
* bare-name imports of leaf modules (``import audit_public_wildfire_models``)
  — experiment/attic dirs are hyphenated non-packages, so their modules are
  only reachable as bare names after a sys.path insertion. We map every module
  filename under experiments/ and attic/ to its owning directory, which makes
  those path-based loads trivially detectable from the import statement alone.

Dotted imports additionally must RESOLVE: a ``scripts.x``/``src.x`` import
whose module file does not exist under scripts/ or src/ is either dead code or
a sys.path trick reaching a leaf module by a spine-shaped name (that is how a
broken ``scripts.analyze_wrc_enrichment`` import in an experiment stayed
invisible to the zone check — the head segment looked like a legal zone). An
unresolvable dotted import whose terminal module file lives in a leaf dir is
attributed to that leaf's zone, so a sibling reach is a sibling violation no
matter how the module is spelled.

Relative imports (level > 0) cannot leave their own package and are ignored.
"""

from __future__ import annotations

import ast
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

LEAF_TOPS = ("experiments", "attic")
SPINE_TOP = "src"


def _python_files(top: str) -> list[Path]:
    root = PROJECT_ROOT / top
    return sorted(root.rglob("*.py")) if root.is_dir() else []


def _zone(path: Path) -> tuple[str, ...]:
    """('experiments', '<name>') / ('attic', '<name>') / ('src',) / ('scripts',)."""
    parts = path.relative_to(PROJECT_ROOT).parts
    if parts[0] in LEAF_TOPS and len(parts) > 1:
        return (parts[0], parts[1])
    return (parts[0],)


def _leaf_module_owners() -> dict[str, set[tuple[str, ...]]]:
    """Bare module name -> leaf zones defining it (e.g. a sibling experiment)."""
    owners: dict[str, set[tuple[str, ...]]] = {}
    for top in LEAF_TOPS:
        for path in _python_files(top):
            owners.setdefault(path.stem, set()).add(_zone(path))
    return owners


def _imported_modules(path: Path) -> set[str]:
    """Absolute module names imported by the file (``a.b`` kept dotted)."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            modules.add(node.module)
    return modules


def _module_resolves(module: str) -> bool:
    """True if a dotted module name maps to a real file/package in this repo.

    ``a.b.c`` resolves as ``a/b/c.py``, ``a/b/c/__init__.py``, or a namespace
    package directory ``a/b/c/`` — the same shapes the runtime import system
    accepts with the project root on sys.path.
    """
    base = PROJECT_ROOT.joinpath(*module.split("."))
    return base.with_suffix(".py").is_file() or (base / "__init__.py").is_file() or base.is_dir()


def _leaf_zones_imported(path: Path, owners: dict[str, set[tuple[str, ...]]]) -> set[tuple]:
    """Every experiments/attic zone the file imports from, however it loads it."""
    zones: set[tuple[str, ...]] = set()
    for module in _imported_modules(path):
        parts = module.split(".")
        head = parts[0]
        if head in LEAF_TOPS:
            zones.add(tuple(parts[:2]) if len(parts) > 1 else (head,))
        elif head in owners:
            zones.update(owners[head])
        elif head in ("scripts", SPINE_TOP) and not _module_resolves(module):
            # A spine-shaped dotted import with no file behind it: if the
            # terminal module's file lives in a leaf dir, this is a path-trick
            # load of that leaf, and it belongs to that leaf's zone.
            if parts[-1] in owners:
                zones.update(owners[parts[-1]])
    return zones


def test_no_experiment_imports_a_sibling_experiment() -> None:
    owners = _leaf_module_owners()
    violations = []
    for path in _python_files("experiments"):
        own = _zone(path)
        for zone in _leaf_zones_imported(path, owners):
            if zone[0] == "experiments" and zone != own:
                violations.append(f"{path.relative_to(PROJECT_ROOT)} imports from {'/'.join(zone)}")
    assert violations == [], (
        "ADR-001 decision 4: experiments never import each other; anything two "
        f"experiments need is spine. Violations: {violations}"
    )


def test_spine_imports_no_leaf_and_no_scripts() -> None:
    violations = []
    for path in _python_files(SPINE_TOP):
        for module in _imported_modules(path):
            if module.split(".")[0] in (*LEAF_TOPS, "scripts"):
                violations.append(f"{path.relative_to(PROJECT_ROOT)} imports {module}")
    assert violations == [], (
        f"ADR-001 decision 4: src/ imports nothing from experiments/, attic/, "
        f"or scripts/. Violations: {violations}"
    )


def test_every_dotted_spine_or_scripts_import_resolves_to_a_file() -> None:
    violations = []
    for top in (*LEAF_TOPS, "scripts", SPINE_TOP):
        for path in _python_files(top):
            for module in sorted(_imported_modules(path)):
                if module.split(".")[0] not in ("scripts", SPINE_TOP):
                    continue
                if not _module_resolves(module):
                    violations.append(
                        f"{path.relative_to(PROJECT_ROOT)} imports {module}, "
                        "which resolves to no module file"
                    )
    assert violations == [], (
        "every scripts.*/src.* dotted import must resolve to a real module "
        "file; a dangling dotted import is dead code or a sys.path trick "
        f"reaching into a leaf dir. Violations: {violations}"
    )


def test_no_leaf_module_is_imported_by_spine() -> None:
    owners = _leaf_module_owners()
    violations = []
    for path in _python_files(SPINE_TOP):
        for zone in _leaf_zones_imported(path, owners):
            violations.append(f"{path.relative_to(PROJECT_ROOT)} imports from {'/'.join(zone)}")
    assert violations == [], (
        "ADR-001 decision 4: no module under experiments/ or attic/ is ever "
        f"imported by src/. Violations: {violations}"
    )
