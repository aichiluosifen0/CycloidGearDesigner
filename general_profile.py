from dataclasses import dataclass
from numbers import Integral, Real

import numpy as np

from core import CycloidParameters


@dataclass(frozen=True)
class GeneralBranchDiagnostic:
    branch_index: int
    phase_offset: float
    S_min: float
    h_min: float
    h_max: float
    h_sign_changes: int
    is_offset_regular: bool


@dataclass(frozen=True)
class GeneralProfileResult:
    parameters: CycloidParameters
    points: np.ndarray
    phase_angles: np.ndarray
    phase_radius: np.ndarray
    branches: tuple[GeneralBranchDiagnostic, ...]
    bins_per_tooth: int
    samples_per_bin: int
    sample_levels: int
    radial_convergence_change: float | None
    radial_tolerance: float
    sampling_converged: bool
    candidate_point_count: int
    missing_phase_bin_count: int
    angular_resolution: float
    polyline_sagitta_estimate: float
    seam_length: float
    is_offset_regular: bool
    warnings: tuple[str, ...]

    @property
    def point_count(self) -> int:
        return len(self.points)

    @property
    def radius_range(self) -> tuple[float, float]:
        radius = np.linalg.norm(self.points, axis=-1)
        return float(np.min(radius)), float(np.max(radius))

    @property
    def is_usable_candidate(self) -> bool:
        return self.is_offset_regular and self.sampling_converged


def _branch_curvature_numerator(phi, parameters, k, phase_offset):
    beta = (k - 1.0) * phi + phase_offset
    return (
        parameters.Rp**2
        + parameters.e**2 * k**3
        - parameters.e
        * parameters.Rp
        * k
        * (k + 1.0)
        * np.cos(beta)
    )


def _reconstruct_at_density(
    parameters,
    bins_per_tooth,
    samples_per_bin,
    phi_limit,
):
    delta = parameters.delta
    k = parameters.Zp / delta
    tooth_pitch = 2.0 * np.pi / parameters.Zc
    phase_radius = np.full(bins_per_tooth, np.inf, dtype=float)
    phase_counts = np.zeros(bins_per_tooth, dtype=int)
    candidate_per_branch = parameters.Zc * bins_per_tooth * delta * samples_per_bin
    branch_diagnostics = []

    for branch_index in range(delta):
        pin_angle = 2.0 * np.pi * branch_index / parameters.Zp
        phase_offset = -k * pin_angle
        phi = np.linspace(0.0, phi_limit, candidate_per_branch, endpoint=False)
        first = np.stack((np.cos(phi), np.sin(phi)), axis=-1)
        second_angle = k * phi + phase_offset
        second = np.stack((np.cos(second_angle), np.sin(second_angle)), axis=-1)
        q = parameters.Rp * first - parameters.e * second
        A = parameters.Rp * first - parameters.e * k * second
        S = np.linalg.norm(A, axis=-1)
        if np.any(S <= 1e-9 * max(parameters.Rp, parameters.e * k)):
            raise ValueError(f"branch {branch_index} has a singular generating curve")

        curvature = _branch_curvature_numerator(
            phi, parameters, k, phase_offset
        ) / S**3
        h = 1.0 - parameters.rp * curvature
        nonzero_signs = np.sign(h[np.abs(h) > 0.0])
        sign_changes = int(
            np.count_nonzero(nonzero_signs[:-1] * nonzero_signs[1:] < 0.0)
        )
        branch_regular = bool(
            np.all(np.abs(h) > 1e-12) and sign_changes == 0
        )
        branch_diagnostics.append(
            GeneralBranchDiagnostic(
                branch_index=branch_index,
                phase_offset=float(phase_offset),
                S_min=float(np.min(S)),
                h_min=float(np.min(h)),
                h_max=float(np.max(h)),
                h_sign_changes=sign_changes,
                is_offset_regular=branch_regular,
            )
        )

        candidate_points = q - parameters.rp * A / S[:, None]
        radius = np.linalg.norm(candidate_points, axis=-1)
        if np.any(radius <= 0.0):
            raise ValueError(f"branch {branch_index} produces a non-positive radius")
        angle = np.mod(
            np.arctan2(candidate_points[:, 1], candidate_points[:, 0]),
            tooth_pitch,
        )
        bin_index = np.minimum(
            (angle / tooth_pitch * bins_per_tooth).astype(int),
            bins_per_tooth - 1,
        )
        np.minimum.at(phase_radius, bin_index, radius)
        np.add.at(phase_counts, bin_index, 1)

    return (
        phase_radius,
        phase_counts,
        tuple(branch_diagnostics),
        candidate_per_branch * delta,
    )


def generate_general_profile(
    parameters: CycloidParameters,
    bins_per_tooth: int = 256,
    samples_per_bin: int = 4,
    max_sampling_levels: int = 7,
    radial_tolerance: float = 1e-5,
    max_candidate_points: int = 10_000_000,
) -> GeneralProfileResult:
    if not isinstance(parameters, CycloidParameters):
        raise TypeError("parameters must be CycloidParameters")
    if parameters.delta == 1:
        raise ValueError("Delta=1 must use core.evaluate_profile")
    if isinstance(bins_per_tooth, bool) or not isinstance(bins_per_tooth, Integral):
        raise TypeError("bins_per_tooth must be an integer")
    if bins_per_tooth < 32:
        raise ValueError("bins_per_tooth must be at least 32")
    if isinstance(samples_per_bin, bool) or not isinstance(samples_per_bin, Integral):
        raise TypeError("samples_per_bin must be an integer")
    if samples_per_bin < 2:
        raise ValueError("samples_per_bin must be at least 2")
    if isinstance(max_sampling_levels, bool) or not isinstance(max_sampling_levels, Integral):
        raise TypeError("max_sampling_levels must be an integer")
    if max_sampling_levels < 1:
        raise ValueError("max_sampling_levels must be positive")
    if isinstance(radial_tolerance, bool) or not isinstance(radial_tolerance, Real):
        raise TypeError("radial_tolerance must be a real number")
    radial_tolerance = float(radial_tolerance)
    if not np.isfinite(radial_tolerance) or radial_tolerance <= 0.0:
        raise ValueError("radial_tolerance must be finite and positive")
    if isinstance(max_candidate_points, bool) or not isinstance(max_candidate_points, Integral):
        raise TypeError("max_candidate_points must be an integer")
    if max_candidate_points <= 0:
        raise ValueError("max_candidate_points must be positive")

    phi_limit = 2.0 * np.pi + 2.0 * np.pi * parameters.delta / parameters.Zc
    previous_radius = None
    radial_change = None
    phase_radius = None
    phase_counts = None
    branches = None
    candidate_count = 0
    density = int(samples_per_bin)
    used_density = density
    levels_used = 0
    converged = False

    for level in range(1, int(max_sampling_levels) + 1):
        used_density = density
        projected_candidates = (
            parameters.Zc
            * int(bins_per_tooth)
            * parameters.delta
            * density
            * parameters.delta
        )
        if projected_candidates > int(max_candidate_points):
            raise ValueError(
                "candidate point budget exceeded; reduce bins_per_tooth/density"
            )
        current_radius, phase_counts, branches, candidate_count = _reconstruct_at_density(
            parameters,
            int(bins_per_tooth),
            density,
            phi_limit,
        )
        levels_used = level
        if previous_radius is not None:
            radial_change = float(
                np.max(np.abs(current_radius - previous_radius))
            )
            if radial_change <= radial_tolerance and np.all(np.isfinite(current_radius)):
                phase_radius = current_radius
                converged = True
                break
        previous_radius = current_radius
        phase_radius = current_radius
        density *= 2

    if phase_radius is None or phase_counts is None or branches is None:
        raise RuntimeError("phase-envelope reconstruction did not execute")
    missing = int(np.count_nonzero(phase_counts == 0))
    if missing:
        raise ValueError(
            f"{missing} angular phase bins are empty; increase density/bins"
        )

    tooth_pitch = 2.0 * np.pi / parameters.Zc
    phase_angles = (np.arange(int(bins_per_tooth), dtype=float) + 0.5) * (
        tooth_pitch / int(bins_per_tooth)
    )
    full_radius = np.tile(phase_radius, parameters.Zc)
    full_angles = (
        np.arange(parameters.Zc * int(bins_per_tooth), dtype=float) + 0.5
    ) * tooth_pitch / int(bins_per_tooth)
    points = np.column_stack(
        (full_radius * np.cos(full_angles), full_radius * np.sin(full_angles))
    )
    angular_resolution = tooth_pitch / int(bins_per_tooth)
    sagitta = float(
        np.max(phase_radius) * angular_resolution**2 / 8.0
    )
    warnings = []
    if not converged:
        warnings.append("phase-envelope density did not reach radial convergence")
    if not all(branch.is_offset_regular for branch in branches):
        invalid_branches = [
            branch.branch_index
            for branch in branches
            if not branch.is_offset_regular
        ]
        warnings.append(
            "offset singularity in branches: "
            + ", ".join(str(index) for index in invalid_branches)
        )
    return GeneralProfileResult(
        parameters=parameters,
        points=points,
        phase_angles=phase_angles,
        phase_radius=phase_radius,
        branches=branches,
        bins_per_tooth=int(bins_per_tooth),
        samples_per_bin=used_density,
        sample_levels=levels_used,
        radial_convergence_change=radial_change,
        radial_tolerance=radial_tolerance,
        sampling_converged=converged,
        candidate_point_count=candidate_count,
        missing_phase_bin_count=missing,
        angular_resolution=float(angular_resolution),
        polyline_sagitta_estimate=sagitta,
        seam_length=float(np.linalg.norm(points[0] - points[-1])),
        is_offset_regular=all(
            branch.is_offset_regular for branch in branches
        ),
        warnings=tuple(warnings),
    )
