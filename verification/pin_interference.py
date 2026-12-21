from dataclasses import dataclass
from numbers import Integral, Real

import numpy as np

from adaptive_sampling import adaptive_sample_profile
from core import CycloidParameters, evaluate_profile, pin_centers_disc


@dataclass(frozen=True)
class PosePinClearance:
    pose_index: int
    theta: float
    min_gap: float
    max_gap: float
    min_gap_pin_index: int
    contact_count: int
    clearance_count: int
    interference_count: int


@dataclass(frozen=True)
class PinInterferenceResult:
    pose_count: int
    pin_count: int
    contact_tolerance: float
    profile_chord_error: float | None
    detection_resolution: float | None
    poses: tuple[PosePinClearance, ...]
    total_interference_contacts: int
    min_gap: float
    max_gap: float
    min_gap_theta: float
    min_gap_pin_index: int
    is_clear: bool
    classification: str


@dataclass(frozen=True)
class LocalPinGapResult:
    theta: float
    pin_index: int
    coarse_segment_index: int
    refined_phi: float
    coarse_gap: float
    refined_gap: float
    gap_change: float
    rounds_used: int
    converged: bool


@dataclass(frozen=True)
class PinInterferenceRefinementLevel:
    target_chord_error: float
    measured_chord_error: float
    point_count: int
    min_gap: float
    max_gap: float
    interference_contacts: int
    detection_resolution: float
    sampling_converged: bool
    offset_sign_change_intervals: int
    is_clear: bool


@dataclass(frozen=True)
class PinInterferenceRefinementResult:
    levels: tuple[PinInterferenceRefinementLevel, ...]
    min_gap_change: float
    gap_converged: bool
    critical_local: LocalPinGapResult | None
    conclusion: str

    @property
    def final_level(self) -> PinInterferenceRefinementLevel:
        return self.levels[-1]


def _validate_profile(points):
    points_array = np.asarray(points, dtype=float)
    if points_array.ndim != 2 or points_array.shape[1] != 2:
        raise ValueError("profile points must have shape (N, 2)")
    if len(points_array) < 4:
        raise ValueError("at least 4 profile points are required")
    if not np.all(np.isfinite(points_array)):
        raise ValueError("profile points must be finite")
    return points_array


def _chunk_size(polygon_count):
    return max(1, 500000 // polygon_count)


def _point_to_segment_distances(point, polygon):
    starts = polygon
    segments = np.roll(polygon, -1, axis=0) - polygon
    lengths_squared = np.maximum(
        np.sum(segments * segments, axis=-1), np.finfo(float).tiny
    )
    fractions = np.sum((point - starts) * segments, axis=-1) / lengths_squared
    fractions = np.clip(fractions, 0.0, 1.0)
    projections = starts + fractions[:, None] * segments
    return np.linalg.norm(point - projections, axis=-1)


def _point_to_polyline_distances(points, polygon):
    starts = polygon
    segments = np.roll(polygon, -1, axis=0) - polygon
    lengths_squared = np.sum(segments * segments, axis=-1)
    lengths_squared = np.maximum(lengths_squared, np.finfo(float).tiny)
    distances = np.empty(len(points), dtype=float)
    chunk = _chunk_size(len(polygon))
    for start in range(0, len(points), chunk):
        stop = min(len(points), start + chunk)
        relative = points[start:stop, None, :] - starts[None, :, :]
        fractions = (
            np.sum(relative * segments[None, :, :], axis=-1)
            / lengths_squared[None, :]
        )
        fractions = np.clip(fractions, 0.0, 1.0)
        projections = (
            starts[None, :, :] + fractions[:, :, None] * segments[None, :, :]
        )
        distances[start:stop] = np.min(
            np.linalg.norm(points[start:stop, None, :] - projections, axis=-1),
            axis=1,
        )
    return distances


def _points_inside_polygon(points, polygon):
    inside = np.empty(len(points), dtype=bool)
    chunk = _chunk_size(len(polygon))
    x_start = polygon[None, :, 0]
    y_start = polygon[None, :, 1]
    x_end = np.roll(polygon[:, 0], -1)[None, :]
    y_end = np.roll(polygon[:, 1], -1)[None, :]
    for start in range(0, len(points), chunk):
        stop = min(len(points), start + chunk)
        x = points[start:stop, 0, None]
        y = points[start:stop, 1, None]
        crosses_vertical_band = (y_start > y) != (y_end > y)
        denominator = np.where(
            crosses_vertical_band,
            y_end - y_start,
            np.where(y_start > y, np.inf, -np.inf),
        )
        intersection_x = x_start + (y - y_start) * (x_end - x_start) / denominator
        crossings = crosses_vertical_band & (x < intersection_x)
        inside[start:stop] = np.logical_xor.reduce(crossings, axis=1)
    return inside


def check_pin_interference(
    parameters: CycloidParameters,
    disc_profile_points,
    pose_count: int = 181,
    contact_tolerance: float = 5e-4,
    profile_chord_error: float | None = None,
) -> PinInterferenceResult:
    if isinstance(pose_count, bool) or not isinstance(pose_count, Integral):
        raise TypeError("pose_count must be an integer")
    if pose_count < 1:
        raise ValueError("pose_count must be positive")
    if isinstance(contact_tolerance, bool) or not isinstance(contact_tolerance, Real):
        raise TypeError("contact_tolerance must be a real number")
    contact_tolerance = float(contact_tolerance)
    if not np.isfinite(contact_tolerance) or contact_tolerance <= 0.0:
        raise ValueError("contact_tolerance must be finite and positive")
    if profile_chord_error is not None:
        if isinstance(profile_chord_error, bool) or not isinstance(profile_chord_error, Real):
            raise TypeError("profile_chord_error must be a real number or None")
        profile_chord_error = float(profile_chord_error)
        if not np.isfinite(profile_chord_error) or profile_chord_error < 0.0:
            raise ValueError("profile_chord_error must be finite and non-negative")
    detection_resolution = (
        None
        if profile_chord_error is None
        else contact_tolerance + profile_chord_error
    )

    profile = _validate_profile(disc_profile_points)
    theta_values = np.linspace(0.0, 2.0 * np.pi, int(pose_count), endpoint=False)
    pose_results = []
    total_interference = 0
    minimum_gap = np.inf
    maximum_gap = -np.inf
    minimum_theta = 0.0
    minimum_pin = 0
    for pose_index, theta in enumerate(theta_values):
        pin_centers = pin_centers_disc(float(theta), parameters)
        unsigned_distances = _point_to_polyline_distances(pin_centers, profile)
        inside = _points_inside_polygon(pin_centers, profile)
        signed_distances = np.where(inside, -unsigned_distances, unsigned_distances)
        gaps = signed_distances - parameters.rp
        contact = np.abs(gaps) <= contact_tolerance
        interference = gaps < -contact_tolerance
        clearance = gaps > contact_tolerance
        pose_min_index = int(np.argmin(gaps))
        pose_min = float(gaps[pose_min_index])
        pose_max = float(np.max(gaps))
        if pose_min < minimum_gap:
            minimum_gap = pose_min
            minimum_theta = float(theta)
            minimum_pin = pose_min_index
        maximum_gap = max(maximum_gap, pose_max)
        count = int(np.count_nonzero(interference))
        total_interference += count
        pose_results.append(
            PosePinClearance(
                pose_index=pose_index,
                theta=float(theta),
                min_gap=pose_min,
                max_gap=pose_max,
                min_gap_pin_index=pose_min_index,
                contact_count=int(np.count_nonzero(contact)),
                clearance_count=int(np.count_nonzero(clearance)),
                interference_count=count,
            )
        )

    if detection_resolution is None:
        classification = "indeterminate_resolution"
    elif minimum_gap < -detection_resolution:
        classification = "interference"
    elif minimum_gap >= detection_resolution:
        classification = "clear"
    else:
        classification = "contact"
    return PinInterferenceResult(
        pose_count=int(pose_count),
        pin_count=parameters.Zp,
        contact_tolerance=contact_tolerance,
        profile_chord_error=profile_chord_error,
        detection_resolution=detection_resolution,
        poses=tuple(pose_results),
        total_interference_contacts=total_interference,
        min_gap=float(minimum_gap),
        max_gap=float(maximum_gap),
        min_gap_theta=minimum_theta,
        min_gap_pin_index=minimum_pin,
        is_clear=total_interference == 0,
        classification=classification,
    )


def refine_pin_gap_at_pose(
    parameters: CycloidParameters,
    profile,
    theta: float,
    pin_index: int,
    neighbor_segments: int = 2,
    interior_points: int = 17,
    rounds: int = 5,
    distance_tolerance: float = 1e-8,
) -> LocalPinGapResult:
    if isinstance(pin_index, bool) or not isinstance(pin_index, Integral):
        raise TypeError("pin_index must be an integer")
    if not 0 <= pin_index < parameters.Zp:
        raise ValueError("pin_index is outside the pin range")
    if isinstance(neighbor_segments, bool) or not isinstance(neighbor_segments, Integral):
        raise TypeError("neighbor_segments must be an integer")
    if neighbor_segments < 0:
        raise ValueError("neighbor_segments must be non-negative")
    if isinstance(interior_points, bool) or not isinstance(interior_points, Integral):
        raise TypeError("interior_points must be an integer")
    if interior_points < 5:
        raise ValueError("interior_points must be at least 5")
    if isinstance(rounds, bool) or not isinstance(rounds, Integral):
        raise TypeError("rounds must be an integer")
    if rounds < 1:
        raise ValueError("rounds must be positive")
    if isinstance(distance_tolerance, bool) or not isinstance(distance_tolerance, Real):
        raise TypeError("distance_tolerance must be a real number")
    distance_tolerance = float(distance_tolerance)
    if not np.isfinite(distance_tolerance) or distance_tolerance <= 0.0:
        raise ValueError("distance_tolerance must be finite and positive")

    phi = np.asarray(profile.phi, dtype=float)
    points = np.asarray(profile.points, dtype=float)
    if (
        phi.ndim != 1
        or points.ndim != 2
        or points.shape[1] != 2
        or len(phi) != len(points)
        or len(phi) < 4
    ):
        raise ValueError("profile must contain matching phi and (N, 2) points")
    if not np.all(np.diff(phi) > 0.0):
        raise ValueError("profile phi values must be strictly increasing")
    pin_center = pin_centers_disc(float(theta), parameters)[pin_index]
    coarse_distances = _point_to_segment_distances(pin_center, points)
    edge_count = len(points)
    coarse_segment = int(np.argmin(coarse_distances))
    coarse_distance = float(coarse_distances[coarse_segment])
    inside = bool(_points_inside_polygon(pin_center[None, :], points)[0])
    sign = -1.0 if inside else 1.0
    coarse_gap = sign * coarse_distance - parameters.rp

    end_phi = np.roll(phi, -1)
    end_phi[-1] = phi[0] + 2.0 * np.pi
    candidate_indices = [
        (coarse_segment + offset) % edge_count
        for offset in range(-neighbor_segments, neighbor_segments + 1)
    ]
    sample_phi = []
    for segment in candidate_indices:
        sample_phi.extend(
            np.linspace(phi[segment], end_phi[segment], int(interior_points))
        )
    sample_phi = np.asarray(sample_phi, dtype=float)
    sample_points = evaluate_profile(sample_phi, parameters).points
    sample_distances = np.linalg.norm(sample_points - pin_center, axis=-1)
    best_index = int(np.argmin(sample_distances))
    best_phi = float(sample_phi[best_index])
    best_distance = float(sample_distances[best_index])
    half_width = float(
        np.max(end_phi[candidate_indices] - phi[candidate_indices])
    ) / (int(interior_points) - 1)
    previous_distance = coarse_distance
    converged = False
    rounds_used = 1

    for _ in range(1, int(rounds)):
        local_phi = np.linspace(
            best_phi - half_width,
            best_phi + half_width,
            int(interior_points),
        )
        local_points = evaluate_profile(local_phi, parameters).points
        local_distances = np.linalg.norm(local_points - pin_center, axis=-1)
        local_index = int(np.argmin(local_distances))
        candidate_distance = float(local_distances[local_index])
        rounds_used += 1
        if candidate_distance < best_distance:
            best_distance = candidate_distance
            best_phi = float(local_phi[local_index])
        if abs(previous_distance - best_distance) <= distance_tolerance:
            converged = True
            break
        previous_distance = best_distance
        half_width /= int(interior_points) - 1

    refined_gap = sign * best_distance - parameters.rp
    return LocalPinGapResult(
        theta=float(theta),
        pin_index=int(pin_index),
        coarse_segment_index=coarse_segment,
        refined_phi=float(best_phi % (2.0 * np.pi)),
        coarse_gap=float(coarse_gap),
        refined_gap=float(refined_gap),
        gap_change=float(refined_gap - coarse_gap),
        rounds_used=rounds_used,
        converged=converged,
    )


def refine_pin_interference(
    parameters: CycloidParameters,
    initial_target_chord_error: float = 1e-3,
    minimum_target_chord_error: float = 1e-5,
    max_levels: int = 4,
    contact_tolerance: float = 5e-4,
    pose_count: int = 73,
    convergence_tolerance: float | None = None,
) -> PinInterferenceRefinementResult:
    for name, value in (
        ("initial_target_chord_error", initial_target_chord_error),
        ("minimum_target_chord_error", minimum_target_chord_error),
        ("contact_tolerance", contact_tolerance),
    ):
        if isinstance(value, bool) or not isinstance(value, Real):
            raise TypeError(f"{name} must be a real number")
        value = float(value)
        if not np.isfinite(value) or value <= 0.0:
            raise ValueError(f"{name} must be finite and positive")
    if float(initial_target_chord_error) < float(minimum_target_chord_error):
        raise ValueError(
            "initial_target_chord_error must be at least minimum_target_chord_error"
        )
    if isinstance(max_levels, bool) or not isinstance(max_levels, Integral):
        raise TypeError("max_levels must be an integer")
    if max_levels < 1:
        raise ValueError("max_levels must be positive")
    if isinstance(pose_count, bool) or not isinstance(pose_count, Integral):
        raise TypeError("pose_count must be an integer")
    if pose_count < 1:
        raise ValueError("pose_count must be positive")
    if convergence_tolerance is None:
        convergence_tolerance = 0.5 * float(contact_tolerance)
    if isinstance(convergence_tolerance, bool) or not isinstance(convergence_tolerance, Real):
        raise TypeError("convergence_tolerance must be a real number or None")
    convergence_tolerance = float(convergence_tolerance)
    if not np.isfinite(convergence_tolerance) or convergence_tolerance <= 0.0:
        raise ValueError("convergence_tolerance must be finite and positive")

    targets = []
    target = float(initial_target_chord_error)
    for _ in range(int(max_levels)):
        target = max(target, float(minimum_target_chord_error))
        if not targets or target < targets[-1]:
            targets.append(target)
        if target <= float(minimum_target_chord_error):
            break
        target *= 0.25

    levels = []
    last_sampling = None
    last_result = None
    for target in targets:
        sampling = adaptive_sample_profile(
            parameters,
            target_chord_error=target,
        )
        result = check_pin_interference(
            parameters,
            sampling.sample.points,
            pose_count=int(pose_count),
            contact_tolerance=float(contact_tolerance),
            profile_chord_error=sampling.estimated_max_chord_error,
        )
        last_sampling = sampling
        last_result = result
        levels.append(
            PinInterferenceRefinementLevel(
                target_chord_error=target,
                measured_chord_error=sampling.estimated_max_chord_error,
                point_count=sampling.final_segments,
                min_gap=result.min_gap,
                max_gap=result.max_gap,
                interference_contacts=result.total_interference_contacts,
                detection_resolution=float(result.detection_resolution),
                sampling_converged=sampling.converged,
                offset_sign_change_intervals=sampling.offset_sign_change_intervals,
                is_clear=result.is_clear,
            )
        )
        if sampling.offset_sign_change_intervals:
            break

    if len(levels) >= 2:
        min_gap_change = abs(levels[-1].min_gap - levels[-2].min_gap)
        gap_converged = min_gap_change <= convergence_tolerance
    else:
        min_gap_change = float("inf")
        gap_converged = False

    final = levels[-1]
    critical_local = None
    if final.offset_sign_change_intervals == 0:
        critical_local = refine_pin_gap_at_pose(
            parameters,
            last_sampling.sample,
            last_result.min_gap_theta,
            last_result.min_gap_pin_index,
        )
    critical_gap = (
        critical_local.refined_gap if critical_local is not None else final.min_gap
    )
    if final.offset_sign_change_intervals:
        conclusion = "invalid_profile"
    elif critical_gap < -final.detection_resolution:
        conclusion = "interference"
    elif not final.sampling_converged or not gap_converged:
        conclusion = "inconclusive"
    elif critical_gap >= final.detection_resolution:
        conclusion = "clear"
    else:
        conclusion = "contact"
    return PinInterferenceRefinementResult(
        levels=tuple(levels),
        min_gap_change=float(min_gap_change),
        gap_converged=gap_converged,
        critical_local=critical_local,
        conclusion=conclusion,
    )
