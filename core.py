from dataclasses import dataclass
from numbers import Integral, Real

import numpy as np
from numpy.typing import NDArray


FloatArray = NDArray[np.float64]


@dataclass(frozen=True)
class CycloidParameters:
    Zp: int = 40
    Zc: int = 39
    Rp: float = 50.0
    rp: float = 2.0
    e: float = 1.5
    B: float = 8.0

    def __post_init__(self) -> None:
        for name in ("Zp", "Zc"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Integral):
                raise TypeError(f"{name} must be an integer")
            if value < 3:
                raise ValueError(f"{name} must be at least 3")
            object.__setattr__(self, name, int(value))
        if self.Zp <= self.Zc:
            raise ValueError("Zp must be greater than Zc")
        for name in ("Rp", "rp", "e", "B"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Real):
                raise TypeError(f"{name} must be a real number")
            value = float(value)
            if not np.isfinite(value) or value <= 0.0:
                raise ValueError(f"{name} must be finite and positive")
            object.__setattr__(self, name, value)

    @property
    def delta(self) -> int:
        return self.Zp - self.Zc

    @property
    def short_amplitude_ratio(self) -> float:
        return self.e * self.Zp / (self.Rp * self.delta)

    @property
    def equivalent_pitch_radii(self) -> tuple[float, float]:
        return (
            self.e * self.Zp / self.delta,
            self.e * self.Zc / self.delta,
        )


@dataclass(frozen=True)
class OutputPinParameters:
    count: int
    distribution_radius: float
    pin_radius: float
    roller_radius: float | None
    hole_radius: float
    phase: float = 0.0

    def __post_init__(self) -> None:
        if isinstance(self.count, bool) or not isinstance(self.count, Integral):
            raise TypeError("count must be an integer")
        if self.count < 1:
            raise ValueError("count must be positive")
        object.__setattr__(self, "count", int(self.count))
        for name in ("distribution_radius", "pin_radius", "hole_radius"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Real):
                raise TypeError(f"{name} must be a real number")
            value = float(value)
            if not np.isfinite(value) or value <= 0.0:
                raise ValueError(f"{name} must be finite and positive")
            object.__setattr__(self, name, value)
        if self.roller_radius is not None:
            if isinstance(self.roller_radius, bool) or not isinstance(self.roller_radius, Real):
                raise TypeError("roller_radius must be a real number or None")
            value = float(self.roller_radius)
            if not np.isfinite(value) or value <= 0.0:
                raise ValueError("roller_radius must be finite and positive")
            object.__setattr__(self, "roller_radius", value)
        if isinstance(self.phase, bool) or not isinstance(self.phase, Real):
            raise TypeError("phase must be a real number")
        phase = float(self.phase)
        if not np.isfinite(phase):
            raise ValueError("phase must be finite")
        object.__setattr__(self, "phase", phase)

    @property
    def effective_radius(self) -> float:
        return self.roller_radius if self.roller_radius is not None else self.pin_radius


@dataclass(frozen=True)
class ProfileSample:
    phi: FloatArray
    points: FloatArray
    pin_center_locus: FloatArray
    locus_derivative: FloatArray
    profile_derivative: FloatArray
    outward_normal: FloatArray
    S: FloatArray
    locus_curvature: FloatArray
    offset_factor: FloatArray
    curvature: FloatArray


@dataclass(frozen=True)
class RegularityResult:
    short_amplitude_ratio: float
    short_amplitude_ok: bool
    S_min: float
    S_max: float
    h_min: float
    h_max: float
    h_sign_changes: int
    is_regular: bool


def unit_vector(angle: float | FloatArray) -> FloatArray:
    angle_array = np.asarray(angle, dtype=float)
    return np.stack((np.cos(angle_array), np.sin(angle_array)), axis=-1)


def rotation_matrix(angle: float | FloatArray) -> FloatArray:
    angle_array = np.asarray(angle, dtype=float)
    cos = np.cos(angle_array)
    sin = np.sin(angle_array)
    return np.stack(
        (np.stack((cos, -sin), axis=-1), np.stack((sin, cos), axis=-1)),
        axis=-2,
    )


def rotate(points: FloatArray, angle: float | FloatArray) -> FloatArray:
    points_array = np.asarray(points, dtype=float)
    if points_array.shape[-1] != 2:
        raise ValueError("points must have a final dimension of 2")
    return np.einsum("...ij,...j->...i", rotation_matrix(angle), points_array)


def transmission_ratio(parameters: CycloidParameters) -> float:
    return -parameters.Zc / parameters.delta


def output_speed_rpm(input_speed_rpm: float, parameters: CycloidParameters) -> float:
    return -float(input_speed_rpm) * parameters.delta / parameters.Zc


def disc_angle(theta: float | FloatArray, parameters: CycloidParameters) -> FloatArray:
    return -np.asarray(theta, dtype=float) * parameters.delta / parameters.Zc


def disc_center(theta: float | FloatArray, parameters: CycloidParameters) -> FloatArray:
    return parameters.e * unit_vector(theta)


def disc_to_fixed(
    points: FloatArray,
    theta: float | FloatArray,
    parameters: CycloidParameters,
) -> FloatArray:
    return disc_center(theta, parameters) + rotate(points, disc_angle(theta, parameters))


def fixed_to_disc(
    points: FloatArray,
    theta: float | FloatArray,
    parameters: CycloidParameters,
) -> FloatArray:
    return rotate(
        np.asarray(points, dtype=float) - disc_center(theta, parameters),
        -disc_angle(theta, parameters),
    )


def pin_angles(parameters: CycloidParameters) -> FloatArray:
    return np.arange(parameters.Zp, dtype=float) * (2.0 * np.pi / parameters.Zp)


def pin_centers_fixed(parameters: CycloidParameters) -> FloatArray:
    return parameters.Rp * unit_vector(pin_angles(parameters))


def pin_centers_disc(
    theta: float | FloatArray,
    parameters: CycloidParameters,
) -> FloatArray:
    theta_array = np.asarray(theta, dtype=float)
    first_angle = pin_angles(parameters) + theta_array[..., None] * parameters.delta / parameters.Zc
    second_angle = theta_array[..., None] * parameters.Zp / parameters.Zc
    return parameters.Rp * unit_vector(first_angle) - parameters.e * unit_vector(second_angle)


def _require_unit_tooth_difference(parameters: CycloidParameters) -> None:
    if parameters.delta != 1:
        raise NotImplementedError("working-profile generation currently requires Zp - Zc == 1")


def pin_center_locus(
    phi: float | FloatArray,
    parameters: CycloidParameters,
) -> FloatArray:
    _require_unit_tooth_difference(parameters)
    phi_array = np.asarray(phi, dtype=float)
    return parameters.Rp * unit_vector(phi_array) - parameters.e * unit_vector(parameters.Zp * phi_array)


def evaluate_profile(
    phi: float | FloatArray,
    parameters: CycloidParameters,
) -> ProfileSample:
    _require_unit_tooth_difference(parameters)
    phi_array = np.asarray(phi, dtype=float)
    q = pin_center_locus(phi_array, parameters)
    A = parameters.Rp * unit_vector(phi_array) - parameters.e * parameters.Zp * unit_vector(
        parameters.Zp * phi_array
    )
    S = np.linalg.norm(A, axis=-1)
    if np.any(S <= 0.0):
        raise ValueError("pin-center locus is singular: S must be positive")

    outward_normal = A / S[..., None]
    points = q - parameters.rp * outward_normal
    q_derivative = np.stack((-A[..., 1], A[..., 0]), axis=-1)
    beta = parameters.Zc * phi_array
    numerator = (
        parameters.Rp**2
        + parameters.e**2 * parameters.Zp**3
        - parameters.e
        * parameters.Rp
        * parameters.Zp
        * (parameters.Zp + 1)
        * np.cos(beta)
    )
    locus_curvature = numerator / S**3
    h = 1.0 - parameters.rp * locus_curvature
    curvature = np.divide(
        locus_curvature,
        np.abs(h),
        out=np.full(np.shape(locus_curvature), np.inf, dtype=float),
        where=np.abs(h) > 0.0,
    )
    return ProfileSample(
        phi=phi_array,
        points=points,
        pin_center_locus=q,
        locus_derivative=q_derivative,
        profile_derivative=h[..., None] * q_derivative,
        outward_normal=outward_normal,
        S=S,
        locus_curvature=locus_curvature,
        offset_factor=h,
        curvature=curvature,
    )


def sample_profile(parameters: CycloidParameters, num_points: int = 2048) -> ProfileSample:
    if isinstance(num_points, bool) or not isinstance(num_points, Integral):
        raise TypeError("num_points must be an integer")
    if num_points < 3:
        raise ValueError("num_points must be at least 3")
    phi = np.arange(num_points, dtype=float) * (2.0 * np.pi / num_points)
    return evaluate_profile(phi, parameters)


def curvature_radius(curvature: float | FloatArray) -> FloatArray:
    curvature_array = np.asarray(curvature, dtype=float)
    return np.divide(
        1.0,
        np.abs(curvature_array),
        out=np.full(np.shape(curvature_array), np.inf, dtype=float),
        where=np.abs(curvature_array) > 0.0,
    )


def minimum_curvature_radius(sample: ProfileSample) -> float:
    radii = curvature_radius(sample.curvature)
    finite_radii = radii[np.isfinite(radii)]
    return float(np.min(finite_radii)) if finite_radii.size else float("inf")


def assess_regularity(
    sample: ProfileSample,
    parameters: CycloidParameters,
    singular_tolerance: float = 1e-10,
) -> RegularityResult:
    if isinstance(singular_tolerance, bool) or not isinstance(singular_tolerance, Real):
        raise TypeError("singular_tolerance must be a real number")
    if not np.isfinite(singular_tolerance) or singular_tolerance <= 0.0:
        raise ValueError("singular_tolerance must be finite and positive")
    S = np.asarray(sample.S, dtype=float)
    h = np.asarray(sample.offset_factor, dtype=float)
    nonzero_signs = np.sign(h[np.abs(h) > 0.0]).ravel()
    sign_changes = int(np.count_nonzero(nonzero_signs[:-1] * nonzero_signs[1:] < 0.0))
    S_ok = bool(np.all(S > singular_tolerance))
    h_ok = bool(np.all(np.abs(h) > singular_tolerance)) and sign_changes == 0
    short_amplitude_ok = parameters.short_amplitude_ratio < 1.0
    return RegularityResult(
        short_amplitude_ratio=parameters.short_amplitude_ratio,
        short_amplitude_ok=short_amplitude_ok,
        S_min=float(np.min(S)),
        S_max=float(np.max(S)),
        h_min=float(np.min(h)),
        h_max=float(np.max(h)),
        h_sign_changes=sign_changes,
        is_regular=S_ok and h_ok,
    )


def analytic_closure_error(parameters: CycloidParameters) -> float:
    endpoints = evaluate_profile(np.array([0.0, 2.0 * np.pi]), parameters).points
    return float(np.linalg.norm(endpoints[1] - endpoints[0]))


def rotational_period_error(parameters: CycloidParameters, num_points: int = 1000) -> float:
    sample = sample_profile(parameters, num_points)
    pitch_angle = 2.0 * np.pi / parameters.Zc
    shifted = evaluate_profile(sample.phi + pitch_angle, parameters).points
    rotated = rotate(sample.points, pitch_angle)
    return float(np.max(np.linalg.norm(shifted - rotated, axis=-1)))


def output_pin_angles(parameters: OutputPinParameters) -> FloatArray:
    return parameters.phase + np.arange(parameters.count, dtype=float) * (
        2.0 * np.pi / parameters.count
    )


def output_pin_centers(
    theta: float | FloatArray,
    cycloid: CycloidParameters,
    output: OutputPinParameters,
) -> FloatArray:
    angles = output_pin_angles(output) + disc_angle(theta, cycloid)[..., None]
    return output.distribution_radius * unit_vector(angles)


def output_hole_centers(
    theta: float | FloatArray,
    cycloid: CycloidParameters,
    output: OutputPinParameters,
) -> FloatArray:
    return disc_center(theta, cycloid)[..., None, :] + output_pin_centers(theta, cycloid, output)


def output_pin_centers_disc(
    theta: float | FloatArray,
    cycloid: CycloidParameters,
    output: OutputPinParameters,
) -> FloatArray:
    theta_array = np.asarray(theta, dtype=float)
    relative_angle = theta_array * cycloid.Zp / cycloid.Zc
    hole_centers = output.distribution_radius * unit_vector(output_pin_angles(output))
    return hole_centers - cycloid.e * unit_vector(relative_angle)[..., None, :]


def output_radial_clearance(
    cycloid: CycloidParameters,
    output: OutputPinParameters,
) -> float:
    return output.hole_radius - output.effective_radius - cycloid.e
