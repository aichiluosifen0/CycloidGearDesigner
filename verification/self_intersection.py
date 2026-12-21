from dataclasses import dataclass
from numbers import Integral, Real

import numpy as np


@dataclass(frozen=True)
class IntersectionPair:
    first_edge: int
    second_edge: int
    point: tuple[float, float]


@dataclass(frozen=True)
class SelfIntersectionResult:
    input_point_count: int
    normalized_point_count: int
    normalized_closing_endpoint: bool
    edge_count: int
    intersection_count: int
    pairs: tuple[IntersectionPair, ...]
    truncated: bool
    area_tolerance: float

    @property
    def has_self_intersection(self) -> bool:
        return self.intersection_count > 0


def _validate_points(points):
    points_array = np.asarray(points, dtype=float)
    if points_array.ndim != 2 or points_array.shape[1] != 2:
        raise ValueError("points must have shape (N, 2)")
    if len(points_array) < 4:
        raise ValueError("at least 4 points are required")
    if not np.all(np.isfinite(points_array)):
        raise ValueError("points must be finite")
    return points_array


def _normalize_closed_points(points, tolerance):
    normalized = [points[0]]
    for point in points[1:]:
        if np.linalg.norm(point - normalized[-1]) > tolerance:
            normalized.append(point)
    closing_endpoint = False
    if len(normalized) > 1 and np.linalg.norm(normalized[0] - normalized[-1]) <= tolerance:
        normalized.pop()
        closing_endpoint = True
    if len(normalized) < 4:
        raise ValueError("at least 4 distinct consecutive points are required")
    return np.asarray(normalized, dtype=float), closing_endpoint


def _orientation(start, end, point):
    return float(
        (end[0] - start[0]) * (point[1] - start[1])
        - (end[1] - start[1]) * (point[0] - start[0])
    )


def _within_bounds(point, start, end, tolerance):
    return (
        min(start[0], end[0]) - tolerance <= point[0] <= max(start[0], end[0]) + tolerance
        and min(start[1], end[1]) - tolerance <= point[1] <= max(start[1], end[1]) + tolerance
    )


def _point_on_segment(point, start, end, area_tolerance, length_tolerance):
    return (
        abs(_orientation(start, end, point)) <= area_tolerance
        and _within_bounds(point, start, end, length_tolerance)
    )


def _collinear_overlap_point(start_a, end_a, start_b, end_b, area_tolerance, tolerance):
    if max(
        abs(_orientation(start_a, end_a, start_b)),
        abs(_orientation(start_a, end_a, end_b)),
        abs(_orientation(start_b, end_b, start_a)),
        abs(_orientation(start_b, end_b, end_a)),
    ) > area_tolerance:
        return None
    use_x = (
        max(start_a[0], end_a[0]) - min(start_a[0], end_a[0])
        >= max(start_a[1], end_a[1]) - min(start_a[1], end_a[1])
    )
    axis = 0 if use_x else 1
    low = max(min(start_a[axis], end_a[axis]), min(start_b[axis], end_b[axis]))
    high = min(max(start_a[axis], end_a[axis]), max(start_b[axis], end_b[axis]))
    if low > high + tolerance:
        return None
    midpoint = 0.5 * (low + high)
    if abs(end_a[axis] - start_a[axis]) > tolerance:
        fraction = (midpoint - start_a[axis]) / (end_a[axis] - start_a[axis])
        return tuple(float(value) for value in start_a + fraction * (end_a - start_a))
    if abs(end_b[axis] - start_b[axis]) > tolerance:
        fraction = (midpoint - start_b[axis]) / (end_b[axis] - start_b[axis])
        return tuple(float(value) for value in start_b + fraction * (end_b - start_b))
    return tuple(float(value) for value in start_a)


def _segment_intersection(start_a, end_a, start_b, end_b, area_tolerance, tolerance):
    first_b = _orientation(start_a, end_a, start_b)
    first_e = _orientation(start_a, end_a, end_b)
    second_b = _orientation(start_b, end_b, start_a)
    second_e = _orientation(start_b, end_b, end_a)

    if (
        (first_b > area_tolerance and first_e < -area_tolerance)
        or (first_b < -area_tolerance and first_e > area_tolerance)
    ) and (
        (second_b > area_tolerance and second_e < -area_tolerance)
        or (second_b < -area_tolerance and second_e > area_tolerance)
    ):
        denominator = (end_a[0] - start_a[0]) * (end_b[1] - start_b[1]) - (
            end_a[1] - start_a[1]
        ) * (end_b[0] - start_b[0])
        if abs(denominator) > np.finfo(float).eps:
            fraction = (
                (start_b[0] - start_a[0]) * (end_b[1] - start_b[1])
                - (start_b[1] - start_a[1]) * (end_b[0] - start_b[0])
            ) / denominator
            point = start_a + fraction * (end_a - start_a)
            return True, tuple(float(value) for value in point)

    for point, start, end in (
        (start_b, start_a, end_a),
        (end_b, start_a, end_a),
        (start_a, start_b, end_b),
        (end_a, start_b, end_b),
    ):
        if _point_on_segment(point, start, end, area_tolerance, tolerance):
            return True, tuple(float(value) for value in point)

    point = _collinear_overlap_point(
        start_a, end_a, start_b, end_b, area_tolerance, tolerance
    )
    if point is not None:
        return True, point
    return False, None


def check_self_intersections(
    points,
    tolerance: float = 1e-9,
    max_report: int = 20,
) -> SelfIntersectionResult:
    if isinstance(tolerance, bool) or not isinstance(tolerance, Real):
        raise TypeError("tolerance must be a real number")
    tolerance = float(tolerance)
    if not np.isfinite(tolerance) or tolerance <= 0.0:
        raise ValueError("tolerance must be finite and positive")
    if isinstance(max_report, bool) or not isinstance(max_report, Integral):
        raise TypeError("max_report must be an integer")
    if max_report < 0:
        raise ValueError("max_report must be non-negative")

    input_points = _validate_points(points)
    points_array, normalized_closing_endpoint = _normalize_closed_points(
        input_points, tolerance
    )
    starts = points_array
    ends = np.roll(points_array, -1, axis=0)
    edge_count = len(points_array)
    minima = np.minimum(starts, ends)
    maxima = np.maximum(starts, ends)
    scale = float(np.max(np.max(points_array, axis=0) - np.min(points_array, axis=0)))
    area_tolerance = tolerance * max(scale, np.finfo(float).tiny)

    order = np.argsort(minima[:, 0], kind="stable")
    active = []
    intersection_count = 0
    reported = []
    for first_edge in order:
        first_edge = int(first_edge)
        min_x = minima[first_edge, 0]
        active = [
            int(edge)
            for edge in active
            if maxima[int(edge), 0] >= min_x - tolerance
        ]
        for second_edge in active:
            if abs(first_edge - second_edge) in (1, edge_count - 1):
                continue
            if (
                maxima[second_edge, 1] < minima[first_edge, 1] - tolerance
                or minima[second_edge, 1] > maxima[first_edge, 1] + tolerance
            ):
                continue
            intersects, point = _segment_intersection(
                starts[first_edge],
                ends[first_edge],
                starts[second_edge],
                ends[second_edge],
                area_tolerance,
                tolerance,
            )
            if intersects:
                intersection_count += 1
                if len(reported) < max_report and point is not None:
                    reported.append(
                        IntersectionPair(
                            first_edge=min(first_edge, second_edge),
                            second_edge=max(first_edge, second_edge),
                            point=point,
                        )
                    )
        active.append(first_edge)

    return SelfIntersectionResult(
        input_point_count=len(input_points),
        normalized_point_count=len(points_array),
        normalized_closing_endpoint=normalized_closing_endpoint,
        edge_count=edge_count,
        intersection_count=intersection_count,
        pairs=tuple(reported),
        truncated=intersection_count > len(reported),
        area_tolerance=area_tolerance,
    )
