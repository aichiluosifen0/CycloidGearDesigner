import csv
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from core import ProfileSample


@dataclass(frozen=True)
class CsvExportResult:
    path: Path
    row_count: int
    closed: bool
    columns: tuple[str, ...]
    nonfinite_curvature_count: int = 0


def _validate_points(points):
    points_array = np.asarray(points, dtype=float)
    if points_array.ndim != 2 or points_array.shape[1] != 2:
        raise ValueError("points must have shape (N, 2)")
    if len(points_array) < 3:
        raise ValueError("at least 3 points are required")
    if not np.all(np.isfinite(points_array)):
        raise ValueError("points must be finite")
    return points_array


def _prepare_path(path):
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    return output


def _validate_metadata(metadata):
    if metadata is None:
        return {}
    if not isinstance(metadata, Mapping):
        raise TypeError("metadata must be a mapping or None")
    validated = {}
    for key, value in metadata.items():
        if not isinstance(key, str) or not key.strip():
            raise ValueError("metadata keys must be non-empty strings")
        if "\n" in key or "\r" in key or ":" in key:
            raise ValueError("metadata keys must not contain newline or colon")
        if isinstance(value, (Mapping, list, tuple, np.ndarray)):
            raise TypeError("metadata values must be scalars")
        text = str(value)
        if "\n" in text or "\r" in text:
            raise ValueError("metadata values must not contain newlines")
        validated[key] = text
    return validated


def _write_metadata(handle, metadata):
    handle.write("# CycloidGear Designer coordinate export\n")
    handle.write("# units: mm\n")
    for key, value in metadata.items():
        if isinstance(value, bool):
            value = "true" if value else "false"
        handle.write(f"# {key}: {value}\n")


def export_coordinates_csv(
    path,
    points,
    close_curve: bool = True,
    coordinate_system: str = "disc",
    metadata: Mapping | None = None,
) -> CsvExportResult:
    if not isinstance(close_curve, bool):
        raise TypeError("close_curve must be a boolean")
    if not isinstance(coordinate_system, str) or not coordinate_system.strip():
        raise ValueError("coordinate_system must be a non-empty string")
    points_array = _validate_points(points)
    input_closed = np.linalg.norm(points_array[0] - points_array[-1]) <= 1e-12
    if close_curve and not input_closed:
        points_array = np.vstack((points_array, points_array[0]))
    output = _prepare_path(path)
    combined_metadata = _validate_metadata(metadata)
    combined_metadata.update(
        {
            "schema": 1,
            "coordinate_system": coordinate_system,
            "point_count": len(points_array) - int(close_curve),
            "closed": close_curve,
        }
    )
    columns = ("index", "x_mm", "y_mm")
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        _write_metadata(handle, combined_metadata)
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(columns)
        for index, point in enumerate(points_array):
            writer.writerow((index, format(point[0], ".15g"), format(point[1], ".15g")))
    return CsvExportResult(
        path=output,
        row_count=len(points_array),
        closed=close_curve,
        columns=columns,
    )


def export_profile_csv(
    path,
    sample: ProfileSample,
    close_curve: bool = True,
) -> CsvExportResult:
    if not isinstance(close_curve, bool):
        raise TypeError("close_curve must be a boolean")
    if not isinstance(sample, ProfileSample):
        raise TypeError("sample must be a ProfileSample")
    phi = np.asarray(sample.phi, dtype=float)
    points = _validate_points(sample.points)
    curvature = np.asarray(sample.curvature, dtype=float)
    if phi.ndim != 1 or len(phi) != len(points) or len(curvature) != len(points):
        raise ValueError("profile arrays must have matching lengths")
    if not np.all(np.isfinite(phi)):
        raise ValueError("profile phi values must be finite")
    if not np.all(np.diff(phi) > 0.0):
        raise ValueError("profile phi values must be strictly increasing")
    closure_phi = float(phi[0] + 2.0 * np.pi)
    if phi[-1] > closure_phi + 1e-12:
        raise ValueError("profile phi span exceeds one revolution")

    finite_curvature = np.isfinite(curvature)
    rows = []
    for index in range(len(points)):
        curvature_text = (
            format(curvature[index], ".15g")
            if finite_curvature[index]
            else ""
        )
        rows.append(
            (
                index,
                phi[index],
                points[index, 0],
                points[index, 1],
                curvature_text,
            )
        )
    input_closed = np.linalg.norm(points[0] - points[-1]) <= 1e-12
    if close_curve and not input_closed:
        if closure_phi <= phi[-1] + 1e-12:
            raise ValueError("profile endpoint is already at the revolution limit")
        rows.append(
            (
                len(rows),
                closure_phi,
                points[0, 0],
                points[0, 1],
                format(curvature[0], ".15g") if np.isfinite(curvature[0]) else "",
            )
        )

    output = _prepare_path(path)
    columns = ("index", "phi_rad", "x_mm", "y_mm", "curvature_1_per_mm")
    nonfinite_count = int(np.count_nonzero(~finite_curvature))
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        _write_metadata(
            handle,
            {
                "schema": 1,
                "coordinate_system": "disc",
                "point_count": len(points),
                "closed": close_curve,
                "nonfinite_curvature_count": nonfinite_count,
            },
        )
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(columns)
        for index, phi_value, x_value, y_value, curvature_value in rows:
            writer.writerow(
                (
                    index,
                    format(phi_value, ".15g"),
                    format(x_value, ".15g"),
                    format(y_value, ".15g"),
                    curvature_value,
                )
            )
    return CsvExportResult(
        path=output,
        row_count=len(rows),
        closed=close_curve,
        columns=columns,
        nonfinite_curvature_count=nonfinite_count,
    )
