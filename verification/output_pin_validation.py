from dataclasses import dataclass
from numbers import Integral, Real

import numpy as np

from core import (
    CycloidParameters,
    OutputPinParameters,
    output_hole_centers,
    output_pin_centers,
    output_radial_clearance,
)


@dataclass(frozen=True)
class OutputPinMotionResult:
    pose_count: int
    pin_count: int
    minimum_center_distance: float
    maximum_center_distance: float
    maximum_radius_error: float
    minimum_surface_clearance: float
    radial_clearance: float
    clearance_tolerance: float
    is_clear: bool
    is_ideal_center_motion: bool


def validate_output_pin_motion(
    cycloid: CycloidParameters,
    output: OutputPinParameters,
    pose_count: int = 361,
    clearance_tolerance: float = 1e-9,
    center_distance_tolerance: float = 1e-9,
) -> OutputPinMotionResult:
    if isinstance(pose_count, bool) or not isinstance(pose_count, Integral):
        raise TypeError("pose_count must be an integer")
    if pose_count < 1:
        raise ValueError("pose_count must be positive")
    for name, value in (
        ("clearance_tolerance", clearance_tolerance),
        ("center_distance_tolerance", center_distance_tolerance),
    ):
        if isinstance(value, bool) or not isinstance(value, Real):
            raise TypeError(f"{name} must be a real number")
        if not np.isfinite(float(value)) or float(value) < 0.0:
            raise ValueError(f"{name} must be finite and non-negative")

    theta = np.linspace(0.0, 2.0 * np.pi, int(pose_count), endpoint=False)
    pins = output_pin_centers(theta, cycloid, output)
    holes = output_hole_centers(theta, cycloid, output)
    center_distances = np.linalg.norm(holes - pins, axis=-1)
    minimum_center_distance = float(np.min(center_distances))
    maximum_center_distance = float(np.max(center_distances))
    maximum_radius_error = float(np.max(np.abs(center_distances - cycloid.e)))
    minimum_surface_clearance = (
        output.hole_radius - output.effective_radius - maximum_center_distance
    )
    radial_clearance = output_radial_clearance(cycloid, output)
    return OutputPinMotionResult(
        pose_count=int(pose_count),
        pin_count=output.count,
        minimum_center_distance=minimum_center_distance,
        maximum_center_distance=maximum_center_distance,
        maximum_radius_error=maximum_radius_error,
        minimum_surface_clearance=float(minimum_surface_clearance),
        radial_clearance=float(radial_clearance),
        clearance_tolerance=float(clearance_tolerance),
        is_clear=minimum_surface_clearance >= -float(clearance_tolerance),
        is_ideal_center_motion=maximum_radius_error <= float(center_distance_tolerance),
    )
