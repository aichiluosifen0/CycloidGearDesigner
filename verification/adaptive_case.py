from dataclasses import dataclass

import numpy as np

from adaptive_sampling import adaptive_sample_profile
from core import CycloidParameters, analytic_closure_error
from general_profile import generate_general_profile
from modification import ModificationParameters, effective_parameters
from verification.pin_interference import (
    check_pin_interference,
    refine_pin_gap_at_pose,
)
from verification.profile_closure import check_profile_closure
from verification.self_intersection import check_self_intersections


@dataclass(frozen=True)
class AdaptiveVerificationResult:
    mode: str
    target_chord_error: float
    measured_chord_error: float
    point_count: int
    outer_diameter: float
    minimum_radius: float
    short_amplitude_ratio: float
    sampling_converged: bool
    is_offset_regular: bool
    closure_passes: bool
    self_intersection_count: int
    min_gap: float
    max_gap: float
    detection_resolution: float
    classification: str
    local_refined_gap: float | None
    local_refinement_converged: bool | None
    warnings: tuple[str, ...]


def run_adaptive_verification(
    parameters: CycloidParameters,
    modification: ModificationParameters,
    target_chord_error: float = 1e-4,
    pose_count: int = 73,
    contact_tolerance: float = 5e-4,
    general_bins: int = 128,
) -> AdaptiveVerificationResult:
    effective = effective_parameters(parameters, modification)
    warnings = []
    if parameters.delta == 1:
        sampling = adaptive_sample_profile(
            effective,
            target_chord_error=target_chord_error,
        )
        points = sampling.sample.points
        measured_error = sampling.estimated_max_chord_error
        sampling_converged = sampling.converged
        is_offset_regular = (
            sampling.offset_sign_change_intervals == 0
            and effective.short_amplitude_ratio < 1.0
        )
        closure_error = analytic_closure_error(effective)
        mode = "Delta=1 adaptive"
        local = None
    else:
        general = generate_general_profile(
            effective,
            bins_per_tooth=general_bins,
            samples_per_bin=4,
        )
        points = general.points
        measured_error = general.polyline_sagitta_estimate
        sampling_converged = general.sampling_converged
        is_offset_regular = general.is_offset_regular
        closure_error = 0.0
        mode = f"Delta={parameters.delta} general"
        warnings.extend(general.warnings)
        local = None

    closure = check_profile_closure(
        points,
        tolerance=1e-6,
        analytic_closure_error=closure_error,
    )
    intersections = check_self_intersections(points, tolerance=1e-9)
    interference = check_pin_interference(
        parameters,
        points,
        pose_count=pose_count,
        contact_tolerance=contact_tolerance,
        profile_chord_error=measured_error,
    )
    detection_resolution = float(interference.detection_resolution)
    local_gap = None
    local_converged = None
    if parameters.delta == 1:
        local = refine_pin_gap_at_pose(
            parameters,
            sampling.sample,
            interference.min_gap_theta,
            interference.min_gap_pin_index,
        )
        local_gap = local.refined_gap
        local_converged = local.converged
        classification_gap = local_gap
    else:
        classification_gap = interference.min_gap

    if not is_offset_regular:
        classification = "invalid_profile"
    elif classification_gap < -detection_resolution:
        classification = "interference"
    elif not sampling_converged:
        classification = "inconclusive"
    elif classification_gap >= detection_resolution:
        classification = "clear"
    else:
        classification = "contact"

    if not closure.passes:
        warnings.append("profile closure check failed")
    if intersections.intersection_count:
        warnings.append("profile has self intersections")
    if not sampling_converged:
        warnings.append("profile sampling did not converge")
    if is_offset_regular is False:
        warnings.append("profile is not offset-regular")
    radii = np.linalg.norm(points, axis=-1)

    return AdaptiveVerificationResult(
        mode=mode,
        target_chord_error=float(target_chord_error),
        measured_chord_error=float(measured_error),
        point_count=len(points),
        outer_diameter=float(2.0 * np.max(radii)),
        minimum_radius=float(np.min(radii)),
        short_amplitude_ratio=effective.short_amplitude_ratio,
        sampling_converged=bool(sampling_converged),
        is_offset_regular=bool(is_offset_regular),
        closure_passes=closure.passes,
        self_intersection_count=intersections.intersection_count,
        min_gap=float(interference.min_gap),
        max_gap=float(interference.max_gap),
        detection_resolution=detection_resolution,
        classification=classification,
        local_refined_gap=None if local_gap is None else float(local_gap),
        local_refinement_converged=local_converged,
        warnings=tuple(warnings),
    )