from dataclasses import dataclass
from numbers import Integral, Real

import numpy as np


@dataclass(frozen=True)
class ClosureCheckResult:
    point_count: int
    endpoint_seam_length: float
    closing_point_repeated: bool
    analytic_closure_error: float | None
    duplicate_pair_count: int
    duplicate_pairs: tuple[tuple[int, int], ...]
    min_chord: float
    max_chord: float
    mean_chord: float
    max_turning_angle: float
    abnormal_jump_indices: tuple[int, ...]
    abnormal_turn_indices: tuple[int, ...]
    tolerance: float
    duplicate_tolerance: float
    closure_error: float | None
    closure_error_source: str
    passes: bool

    @property
    def implicit_closure_length(self) -> float:
        return self.endpoint_seam_length


def _validate_points(points, minimum_count=3):
    points_array = np.asarray(points, dtype=float)
    if points_array.ndim != 2 or points_array.shape[1] != 2:
        raise ValueError("points must have shape (N, 2)")
    if len(points_array) < minimum_count:
        raise ValueError(f"at least {minimum_count} points are required")
    if not np.all(np.isfinite(points_array)):
        raise ValueError("points must be finite")
    return points_array


def _duplicate_pairs(points, tolerance, max_report, skip_closing_pair=False):
    cell_size = max(float(tolerance), np.finfo(float).eps)
    cells = {}
    count = 0
    reported = []
    final_index = len(points) - 1
    for index, point in enumerate(points):
        cell = (int(np.floor(point[0] / cell_size)), int(np.floor(point[1] / cell_size)))
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for other_index in cells.get((cell[0] + dx, cell[1] + dy), ()):
                    if skip_closing_pair and other_index == 0 and index == final_index:
                        continue
                    if np.linalg.norm(point - points[other_index]) <= tolerance:
                        count += 1
                        if len(reported) < max_report:
                            reported.append((other_index, index))
        cells.setdefault(cell, []).append(index)
    return count, tuple(reported)


def check_profile_closure(
    points,
    tolerance: float = 1e-6,
    analytic_closure_error: float | None = None,
    duplicate_tolerance: float = 1e-9,
    max_adjacent_chord: float | None = None,
    max_turning_angle: float | None = None,
    max_report: int = 20,
) -> ClosureCheckResult:
    if isinstance(tolerance, bool) or not isinstance(tolerance, Real):
        raise TypeError("tolerance must be a real number")
    tolerance = float(tolerance)
    if not np.isfinite(tolerance) or tolerance <= 0.0:
        raise ValueError("tolerance must be finite and positive")
    if isinstance(duplicate_tolerance, bool) or not isinstance(duplicate_tolerance, Real):
        raise TypeError("duplicate_tolerance must be a real number")
    duplicate_tolerance = float(duplicate_tolerance)
    if not np.isfinite(duplicate_tolerance) or duplicate_tolerance <= 0.0:
        raise ValueError("duplicate_tolerance must be finite and positive")
    if analytic_closure_error is not None:
        if isinstance(analytic_closure_error, bool) or not isinstance(analytic_closure_error, Real):
            raise TypeError("analytic_closure_error must be a real number or None")
        analytic_closure_error = float(analytic_closure_error)
        if not np.isfinite(analytic_closure_error) or analytic_closure_error < 0.0:
            raise ValueError("analytic_closure_error must be finite and non-negative")
    if max_adjacent_chord is not None:
        if isinstance(max_adjacent_chord, bool) or not isinstance(max_adjacent_chord, Real):
            raise TypeError("max_adjacent_chord must be a real number or None")
        max_adjacent_chord = float(max_adjacent_chord)
        if not np.isfinite(max_adjacent_chord) or max_adjacent_chord <= 0.0:
            raise ValueError("max_adjacent_chord must be finite and positive")
    if max_turning_angle is not None:
        if isinstance(max_turning_angle, bool) or not isinstance(max_turning_angle, Real):
            raise TypeError("max_turning_angle must be a real number or None")
        max_turning_angle = float(max_turning_angle)
        if not np.isfinite(max_turning_angle) or not 0.0 < max_turning_angle <= np.pi:
            raise ValueError("max_turning_angle must be in (0, pi]")
    if isinstance(max_report, bool) or not isinstance(max_report, Integral):
        raise TypeError("max_report must be an integer")
    if max_report < 0:
        raise ValueError("max_report must be non-negative")

    points_array = _validate_points(points)
    point_count = len(points_array)
    closure_length = float(np.linalg.norm(points_array[0] - points_array[-1]))
    closing_point_repeated = closure_length <= duplicate_tolerance
    edges = np.roll(points_array, -1, axis=0) - points_array
    chords = np.linalg.norm(edges, axis=-1)
    edge_angles = np.arctan2(edges[:, 1], edges[:, 0])
    turning = np.abs(
        (np.roll(edge_angles, -1) - edge_angles + np.pi) % (2.0 * np.pi) - np.pi
    )
    duplicate_count, duplicate_pairs = _duplicate_pairs(
        points_array,
        duplicate_tolerance,
        max_report,
        skip_closing_pair=closing_point_repeated,
    )
    jump_indices = ()
    if max_adjacent_chord is not None:
        jump_indices = tuple(int(index) for index in np.flatnonzero(chords > max_adjacent_chord))
    turn_indices = ()
    if max_turning_angle is not None:
        turn_indices = tuple(int(index) for index in np.flatnonzero(turning > max_turning_angle))

    if analytic_closure_error is not None:
        closure_error = analytic_closure_error
        closure_error_source = "analytic"
    elif closing_point_repeated:
        closure_error = closure_length
        closure_error_source = "coincident_endpoints"
    else:
        closure_error = None
        closure_error_source = "unconfirmed"
    passes = (
        closure_error is not None
        and closure_error <= tolerance
        and duplicate_count == 0
        and not jump_indices
        and not turn_indices
    )
    return ClosureCheckResult(
        point_count=point_count,
        endpoint_seam_length=closure_length,
        closing_point_repeated=closing_point_repeated,
        analytic_closure_error=analytic_closure_error,
        duplicate_pair_count=duplicate_count,
        duplicate_pairs=duplicate_pairs,
        min_chord=float(np.min(chords)),
        max_chord=float(np.max(chords)),
        mean_chord=float(np.mean(chords)),
        max_turning_angle=float(np.max(turning)),
        abnormal_jump_indices=jump_indices,
        abnormal_turn_indices=turn_indices,
        tolerance=tolerance,
        duplicate_tolerance=duplicate_tolerance,
        closure_error=None if closure_error is None else float(closure_error),
        closure_error_source=closure_error_source,
        passes=passes,
    )
