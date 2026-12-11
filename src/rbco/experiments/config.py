"""Load strict, checksummed JSON experiment-grid configurations."""

from __future__ import annotations

import hashlib
import inspect
import json
from fractions import Fraction
from pathlib import Path
from typing import Any

from rbco.attackers import ATTACKER_MODES, DEFAULT_ATTACKER
from rbco.experiments.runner import GridConfig
from rbco.scenarios.generators import SCENARIO_BUILDERS

CONFIG_KEYS = frozenset(
    {
        "families",
        "seeds",
        "family_parameters",
        "absolute_tolerance",
        "attacker",
        "attacker_size",
        "attacker_seed",
    }
)
REQUIRED_CONFIG_KEYS = frozenset({"families", "seeds"})
FAMILY_PARAMETER_KEYS = {
    family: frozenset(inspect.signature(builder).parameters) - {"seed"}
    for family, builder in SCENARIO_BUILDERS.items()
}


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def load_grid_config(path: str | Path) -> tuple[GridConfig, str]:
    """Read a grid config, rejecting unknown keys and returning its raw digest."""

    source = Path(path)
    content = source.read_bytes()
    digest = hashlib.sha256(content).hexdigest()

    try:
        payload = json.loads(content.decode("utf-8"), object_pairs_hook=_unique_object)
    except UnicodeDecodeError as error:
        raise ValueError("grid config must be UTF-8 JSON") from error
    except json.JSONDecodeError as error:
        raise ValueError(f"invalid grid config JSON: {error}") from error

    if not isinstance(payload, dict):
        raise ValueError("grid config must be a JSON object")

    unknown = set(payload) - CONFIG_KEYS
    if unknown:
        raise ValueError(f"unknown grid config key(s): {sorted(unknown)!r}")

    missing = REQUIRED_CONFIG_KEYS - set(payload)
    if missing:
        raise ValueError(f"missing grid config key(s): {sorted(missing)!r}")

    families = payload["families"]
    if (
        not isinstance(families, list)
        or not families
        or any(not isinstance(family, str) for family in families)
    ):
        raise ValueError("families must be a nonempty list of names")
    if len(set(families)) != len(families):
        raise ValueError("families must not contain duplicates")
    unknown_families = set(families) - set(SCENARIO_BUILDERS)
    if unknown_families:
        raise ValueError(f"unknown scenario family(s): {sorted(unknown_families)!r}")

    seeds = payload["seeds"]
    if (
        not isinstance(seeds, list)
        or not seeds
        or any(type(seed) is not int for seed in seeds)
    ):
        raise ValueError("seeds must be a nonempty list of integers")
    if len(set(seeds)) != len(seeds):
        raise ValueError("seeds must not contain duplicates")

    family_parameters = payload.get("family_parameters", {})
    if not isinstance(family_parameters, dict):
        raise ValueError("family_parameters must be an object")
    for family, parameters in family_parameters.items():
        if not isinstance(family, str) or family not in families:
            raise ValueError(
                f"family_parameters names undeclared family {family!r}"
            )
        if not isinstance(parameters, dict):
            raise ValueError(f"parameters for {family!r} must be an object")
        unknown_parameters = set(parameters) - FAMILY_PARAMETER_KEYS[family]
        if unknown_parameters:
            raise ValueError(
                f"unknown parameter(s) for {family}: "
                f"{sorted(unknown_parameters)!r}"
            )
        if any(
            not isinstance(name, str) or type(value) is not int
            for name, value in parameters.items()
        ):
            raise ValueError(f"parameters for {family!r} must map names to integers")

    tolerance_text = payload.get("absolute_tolerance", "1/64")
    if not isinstance(tolerance_text, str):
        raise ValueError("absolute_tolerance must be a rational string")
    try:
        tolerance = Fraction(tolerance_text)
    except (ValueError, ZeroDivisionError) as error:
        raise ValueError("absolute_tolerance must be a valid rational string") from error

    attacker = payload.get("attacker", DEFAULT_ATTACKER)
    if not isinstance(attacker, str) or attacker not in ATTACKER_MODES:
        raise ValueError(f"attacker must be one of {list(ATTACKER_MODES)!r}")
    attacker_size = payload.get("attacker_size", 1)
    attacker_seed = payload.get("attacker_seed", 0)
    if type(attacker_size) is not int or type(attacker_seed) is not int:
        raise ValueError("attacker_size and attacker_seed must be integers")
    if attacker == DEFAULT_ATTACKER and (attacker_size != 1 or attacker_seed != 0):
        raise ValueError(
            "attacker_size and attacker_seed require a non-default attacker"
        )

    try:
        config = GridConfig(
            families=tuple(families),
            seeds=tuple(seeds),
            family_parameters=family_parameters,
            absolute_tolerance=tolerance,
            attacker=attacker,
            attacker_size=attacker_size,
            attacker_seed=attacker_seed,
        )
    except (TypeError, ValueError) as error:
        raise ValueError(f"invalid grid configuration: {error}") from error

    return config, digest
