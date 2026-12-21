from dataclasses import dataclass
from numbers import Integral, Real

import numpy as np

from core import CycloidParameters, ProfileSample, evaluate_profile


@dataclass(frozen=True)
class AdaptiveSamplingResult:
    sample: ProfileSample
    initial_segments: int
    final_segments: int
    target_chord_error: float
    estimated_max_chord_error: float
    max_final_chord: float
    max_final_turning_angle: float
    max_depth_hits: int
    max_segment_limit_hits: int
    offset_sign_change_intervals: int
    warnings: tuple[str, ...]

    @property
    def converged(self) -> bool:
        return (
            self.estimated_max_chord_error <= self.target_chord_error
            and self.max_depth_hits == 0
            and self.max_segment_limit_hits == 0
            and self.offset_sign_change_intervals == 0
        )


def _point_to_segment_distance(point, start, end):
    segment = end - start
    length_squared = float(np.dot(segment, segment))
    if length_squared <= 0.0:
        return float(np.linalg.norm(point - start))
    fraction = float(np.dot(point - start, segment) / length_squared)
    fraction = min(1.0, max(0.0, fraction))
    projection = start + fraction * segment
    return float(np.linalg.norm(point - projection))


def _turning_angle(first_derivative, second_derivative):
    first_norm = float(np.linalg.norm(first_derivative))
    second_norm = float(np.linalg.norm(second_derivative))
    if first_norm <= 0.0 or second_norm <= 0.0:
        return 0.0
    first = first_derivative / first_norm
    second = second_derivative / second_norm
    cross = float(first[0] * second[1] - first[1] * second[0])
    dot = float(np.dot(first, second))
    return float(abs(np.arctan2(cross, dot)))


def adaptive_sample_profile(
    parameters: CycloidParameters,
    target_chord_error: float = 1e-3,
    initial_segments: int | None = None,
    max_depth: int = 16,
    max_segments: int = 200000,
    max_chord: float | None = None,
    max_turning_angle: float | None = None,
) -> AdaptiveSamplingResult:
    if isinstance(target_chord_error, bool) or not isinstance(target_chord_error, Real):
        raise TypeError("target_chord_error must be a real number")
    target_chord_error = float(target_chord_error)
    if not np.isfinite(target_chord_error) or target_chord_error <= 0.0:
        raise ValueError("target_chord_error must be finite and positive")
    if initial_segments is None:
        initial_segments = max(720, 60 * parameters.Zc)
    if isinstance(initial_segments, bool) or not isinstance(initial_segments, Integral):
        raise TypeError("initial_segments must be an integer")
    if initial_segments < 8:
        raise ValueError("initial_segments must be at least 8")
    if isinstance(max_depth, bool) or not isinstance(max_depth, Integral):
        raise TypeError("max_depth must be an integer")
    if not 1 <= max_depth <= 30:
        raise ValueError("max_depth must be between 1 and 30")
    if isinstance(max_segments, bool) or not isinstance(max_segments, Integral):
        raise TypeError("max_segments must be an integer")
    if max_segments <= initial_segments:
        raise ValueError("max_segments must exceed initial_segments")
    if max_chord is not None:
        if isinstance(max_chord, bool) or not isinstance(max_chord, Real):
            raise TypeError("max_chord must be a real number or None")
        max_chord = float(max_chord)
        if not np.isfinite(max_chord) or max_chord <= 0.0:
            raise ValueError("max_chord must be finite and positive")
    if max_turning_angle is not None:
        if isinstance(max_turning_angle, bool) or not isinstance(max_turning_angle, Real):
            raise TypeError("max_turning_angle must be a real number or None")
        max_turning_angle = float(max_turning_angle)
        if not np.isfinite(max_turning_angle) or not 0.0 < max_turning_angle <= np.pi:
            raise ValueError("max_turning_angle must be in (0, pi]")

    refinement_tolerance = 0.8 * target_chord_error
    initial_phi = np.linspace(0.0, 2.0 * np.pi, int(initial_segments) + 1)
    initial_sample = evaluate_profile(initial_phi, parameters)
    state = {
        "leaf_count": 0,
        "depth_hits": 0,
        "segment_limit_hits": 0,
    }

    def refine(
        start_phi,
        start_point,
        start_derivative,
        end_phi,
        end_point,
        end_derivative,
        depth,
        future_min_leaves,
    ):
        midpoint_phi = 0.5 * (start_phi + end_phi)
        midpoint_sample = evaluate_profile(midpoint_phi, parameters)
        deviation = _point_to_segment_distance(
            midpoint_sample.points, start_point, end_point
        )
        chord = float(np.linalg.norm(end_point - start_point))
        turning = _turning_angle(start_derivative, end_derivative)
        needs_refinement = deviation > refinement_tolerance
        if max_chord is not None and chord > max_chord:
            needs_refinement = True
        if max_turning_angle is not None and turning > max_turning_angle:
            needs_refinement = True
        if not needs_refinement:
            state["leaf_count"] += 1
            return [start_phi, end_phi]
        if depth >= max_depth:
            state["depth_hits"] += 1
            state["leaf_count"] += 1
            return [start_phi, end_phi]
        if state["leaf_count"] + 2 + future_min_leaves > max_segments:
            state["segment_limit_hits"] += 1
            state["leaf_count"] += 1
            return [start_phi, end_phi]

        midpoint_derivative = midpoint_sample.profile_derivative
        left = refine(
            start_phi,
            start_point,
            start_derivative,
            midpoint_phi,
            midpoint_sample.points,
            midpoint_derivative,
            depth + 1,
            future_min_leaves + 1,
        )
        right = refine(
            midpoint_phi,
            midpoint_sample.points,
            midpoint_derivative,
            end_phi,
            end_point,
            end_derivative,
            depth + 1,
            future_min_leaves,
        )
        return left + right[1:]

    phi_values = [0.0]
    for index in range(int(initial_segments)):
        remaining_initial_segments = int(initial_segments) - index - 1
        segment = refine(
            float(initial_phi[index]),
            initial_sample.points[index],
            initial_sample.profile_derivative[index],
            float(initial_phi[index + 1]),
            initial_sample.points[index + 1],
            initial_sample.profile_derivative[index + 1],
            0,
            remaining_initial_segments,
        )
        phi_values.extend(segment[1:])

    final_phi = np.asarray(phi_values[:-1], dtype=float)
    final_sample = evaluate_profile(final_phi, parameters)
    next_phi = np.roll(final_phi, -1)
    next_phi[-1] = 2.0 * np.pi
    end_sample = evaluate_profile(next_phi, parameters)
    interior_fractions = np.linspace(0.0, 1.0, 11)[1:-1]
    interior_phi = final_phi[:, None] + interior_fractions[None, :] * (
        next_phi - final_phi
    )[:, None]
    interior_sample = evaluate_profile(interior_phi.ravel(), parameters)
    interior_points = interior_sample.points.reshape(
        final_phi.size, interior_fractions.size, 2
    )
    chords = end_sample.points - final_sample.points
    lengths_squared = np.maximum(
        np.sum(chords * chords, axis=-1), np.finfo(float).tiny
    )
    relative = interior_points - final_sample.points[:, None, :]
    fractions_on_chord = np.sum(relative * chords[:, None, :], axis=-1) / lengths_squared[:, None]
    fractions_on_chord = np.clip(fractions_on_chord, 0.0, 1.0)
    projections = final_sample.points[:, None, :] + fractions_on_chord[:, :, None] * chords[:, None, :]
    leaf_errors = np.max(
        np.linalg.norm(interior_points - projections, axis=-1), axis=1
    )
    measured_error = float(np.max(leaf_errors))

    offset_values = np.concatenate(
        (
            final_sample.offset_factor[:, None],
            interior_sample.offset_factor.reshape(
                final_phi.size, interior_fractions.size
            ),
            end_sample.offset_factor[:, None],
        ),
        axis=1,
    )
    offset_sign_change_intervals = int(
        np.count_nonzero(
            (np.min(offset_values, axis=1) < 0.0)
            & (np.max(offset_values, axis=1) > 0.0)
        )
    )

    closing_chords = np.linalg.norm(
        np.roll(final_sample.points, -1, axis=0) - final_sample.points, axis=-1
    )
    edge_vectors = np.roll(final_sample.points, -1, axis=0) - final_sample.points
    edge_angles = np.arctan2(edge_vectors[:, 1], edge_vectors[:, 0])
    turning_angles = np.abs(
        (np.roll(edge_angles, -1) - edge_angles + np.pi) % (2.0 * np.pi) - np.pi
    )
    warnings = []
    if state["depth_hits"]:
        warnings.append(f"{state['depth_hits']} 个区间达到最大递归深度")
    if state["segment_limit_hits"]:
        warnings.append(f"{state['segment_limit_hits']} 个区间达到最大段数限制")
    if offset_sign_change_intervals:
        warnings.append(
            f"{offset_sign_change_intervals} 个区间内 h 变号，齿廓可能非正则"
        )
    return AdaptiveSamplingResult(
        sample=final_sample,
        initial_segments=int(initial_segments),
        final_segments=int(final_phi.size),
        target_chord_error=target_chord_error,
        estimated_max_chord_error=measured_error,
        max_final_chord=float(np.max(closing_chords)),
        max_final_turning_angle=float(np.max(turning_angles)),
        max_depth_hits=int(state["depth_hits"]),
        max_segment_limit_hits=int(state["segment_limit_hits"]),
        offset_sign_change_intervals=offset_sign_change_intervals,
        warnings=tuple(warnings),
    )
