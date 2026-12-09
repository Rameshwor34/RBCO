"""The declared runtime dependencies, and whether the installed ones fit.

``rbco.info`` could name the numeric backend but not say whether it is the
backend the project supports. The trajectory code in
``rbco.risk.vectorized`` needs the numpy 2 generator API, so a numpy 1.x
install imports the package and then fails at the first batched call.

This module holds the declared range in one place, parses it without a
packaging dependency, and compares it with the installed version. An
unreadable version is reported as unknown, never as satisfied. The
declared range is also compared with ``pyproject.toml`` by the test suite,
so the two cannot drift.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib import metadata
import re

DECLARED_REQUIREMENTS = ("numpy>=2.0,<3",)

_CLAUSE = re.compile(r"^\s*(==|>=|<=|>|<|!=)\s*([0-9][0-9A-Za-z.+_-]*)\s*$")


@dataclass(frozen=True, slots=True)
class DependencyStatus:
    """One declared requirement next to the installed version."""

    requirement: str
    name: str
    installed: str | None
    satisfied: bool | None

    def as_dict(self) -> dict[str, object]:
        return {
            "requirement": self.requirement,
            "name": self.name,
            "installed": self.installed,
            "satisfied": self.satisfied,
        }


def _version(text: str) -> tuple[int, ...] | None:
    parts = []

    for chunk in text.strip().split("."):
        digits = ""

        for character in chunk:
            if not character.isdigit():
                break
            digits += character

        if not digits:
            break

        parts.append(int(digits))

    return tuple(parts) if parts else None


def _compare(left: tuple[int, ...], right: tuple[int, ...]) -> int:
    width = max(len(left), len(right))
    padded_left = left + (0,) * (width - len(left))
    padded_right = right + (0,) * (width - len(right))

    if padded_left == padded_right:
        return 0

    return -1 if padded_left < padded_right else 1


def _split(requirement: str) -> tuple[str, list[tuple[str, str]]] | None:
    match = re.match(r"\s*([A-Za-z0-9_.-]+)", requirement)

    if match is None:
        return None

    name = match.group(1)
    rest = requirement[match.end():]
    clauses = []

    for piece in rest.split(","):
        if not piece.strip():
            continue

        clause = _CLAUSE.match(piece)

        if clause is None:
            return None

        clauses.append((clause.group(1), clause.group(2)))

    if not clauses:
        return None

    return name, clauses


def check_requirement(requirement: str, installed: str | None) -> DependencyStatus:
    """Compare one ``name<op>version`` requirement with an installed version."""

    if not isinstance(requirement, str):
        raise TypeError("requirement must be a string.")

    split = _split(requirement)

    if split is None:
        raise ValueError(f"Unreadable requirement: {requirement!r}.")

    name, clauses = split

    if not isinstance(installed, str):
        return DependencyStatus(requirement, name, None, None)

    installed_version = _version(installed)
    clause_versions = [(operator, _version(value)) for operator, value in clauses]

    if installed_version is None or any(
        bound is None for _, bound in clause_versions
    ):
        return DependencyStatus(requirement, name, installed, None)

    satisfied = True

    for operator, bound in clause_versions:
        order = _compare(installed_version, bound)

        if operator == ">=":
            satisfied = satisfied and order >= 0
        elif operator == ">":
            satisfied = satisfied and order > 0
        elif operator == "<=":
            satisfied = satisfied and order <= 0
        elif operator == "<":
            satisfied = satisfied and order < 0
        elif operator == "==":
            satisfied = satisfied and order == 0
        else:
            satisfied = satisfied and order != 0

    return DependencyStatus(requirement, name, installed, satisfied)


def dependency_statuses(
    requirements: tuple[str, ...] = DECLARED_REQUIREMENTS,
) -> tuple[DependencyStatus, ...]:
    """Return one status per declared requirement, using installed metadata."""

    statuses = []

    for requirement in requirements:
        split = _split(requirement)
        name = split[0] if split is not None else requirement

        try:
            installed = metadata.version(name)
        except metadata.PackageNotFoundError:
            installed = None

        statuses.append(check_requirement(requirement, installed))

    return tuple(statuses)
