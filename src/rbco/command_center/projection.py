"""Finite, deterministic perspective projection for stored graph snapshots."""

from __future__ import annotations

from math import cos, isfinite, pi, sin, sqrt
from numbers import Real
from typing import Iterable


def project_event_nodes(
    node_ids: Iterable[str],
    *,
    width: Real,
    height: Real,
    rotation: Real = 0.0,
) -> tuple[dict[str, float], ...]:
    """Project stable node identities on a sphere into finite screen points."""

    for name, value in (("width", width), ("height", height), ("rotation", rotation)):
        if isinstance(value, bool) or not isinstance(value, Real):
            raise TypeError(f"{name} must be a real number.")
        if not isfinite(float(value)):
            raise ValueError(f"{name} must be finite.")
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive.")
    ids = tuple(sorted(set(node_ids)))
    if any(not isinstance(node_id, str) or not node_id for node_id in ids):
        raise ValueError("node_ids must be nonempty strings.")
    count = max(1, len(ids))
    golden_angle = pi * (3 - sqrt(5))
    canvas_scale = min(float(width), float(height)) * 0.54
    cosine, sine = cos(float(rotation)), sin(float(rotation))
    points = []
    for index, node_id in enumerate(ids):
        z = 1 - 2 * (index + 0.5) / count
        radius = sqrt(max(0.0, 1 - z * z))
        angle = golden_angle * index
        x, y = radius * cos(angle), radius * sin(angle)
        rotated_x = x * cosine - z * sine
        rotated_z = x * sine + z * cosine
        perspective = 1.8 / (2.8 - rotated_z)
        point = {
            "node_id": node_id,
            "x": float(width) / 2 + rotated_x * canvas_scale * perspective,
            "y": float(height) / 2 + y * canvas_scale * perspective,
            "z": rotated_z,
        }
        if any(not isfinite(value) for value in point.values() if isinstance(value, float)):
            raise RuntimeError("Projection produced a non-finite screen point.")
        points.append(point)
    return tuple(points)
