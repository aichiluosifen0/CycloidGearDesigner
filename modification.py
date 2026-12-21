from dataclasses import dataclass
from numbers import Integral, Real

import numpy as np

from core import (
    CycloidParameters,
    ProfileSample,
    RegularityResult,
    assess_regularity,
    evaluate_profile,
    minimum_curvature_radius,
    sample_profile,
)


@dataclass(frozen=True)
class ModificationParameters:
    normal_offset: float = 0.0
    radial_shift: float = 0.0

    def __post_init__(self) -> None:
        for name in ("normal_offset", "radial_shift"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Real):
                raise TypeError(f"{name} must be a real number")
            value = float(value)
            if not np.isfinite(value):
                raise ValueError(f"{name} must be finite")
            object.__setattr__(self, name, value)

    @property
    def equivalent_pin_radius_change(self) -> float:
        return -self.normal_offset


@dataclass(frozen=True)
class ModificationComparison:
    modification: ModificationParameters
    effective_parameters: CycloidParameters
    standard_sample: ProfileSample
    modified_sample: ProfileSample
    standard_regularity: RegularityResult
    modified_regularity: RegularityResult
    standard_min_curvature_radius: float
    modified_min_curvature_radius: float
    standard_radius_range: tuple[float, float]
    modified_radius_range: tuple[float, float]


def effective_parameters(
    parameters: CycloidParameters,
    modification: ModificationParameters,
) -> CycloidParameters:
    return CycloidParameters(
        Zp=parameters.Zp,
        Zc=parameters.Zc,
        Rp=parameters.Rp + modification.radial_shift,
        rp=parameters.rp - modification.normal_offset,
        e=parameters.e,
        B=parameters.B,
    )


def evaluate_modified_profile(
    phi,
    parameters: CycloidParameters,
    modification: ModificationParameters,
) -> ProfileSample:
    return evaluate_profile(phi, effective_parameters(parameters, modification))


def sample_modified_profile(
    parameters: CycloidParameters,
    modification: ModificationParameters,
    num_points: int = 2048,
) -> ProfileSample:
    if isinstance(num_points, bool) or not isinstance(num_points, Integral):
        raise TypeError("num_points must be an integer")
    return sample_profile(
        effective_parameters(parameters, modification),
        num_points=num_points,
    )


def compare_modified_profile(
    parameters: CycloidParameters,
    modification: ModificationParameters,
    num_points: int = 4096,
) -> ModificationComparison:
    effective = effective_parameters(parameters, modification)
    standard = sample_profile(parameters, num_points)
    modified = sample_profile(effective, num_points)
    standard_regularity = assess_regularity(standard, parameters)
    modified_regularity = assess_regularity(modified, effective)
    standard_radii = np.linalg.norm(standard.points, axis=-1)
    modified_radii = np.linalg.norm(modified.points, axis=-1)
    return ModificationComparison(
        modification=modification,
        effective_parameters=effective,
        standard_sample=standard,
        modified_sample=modified,
        standard_regularity=standard_regularity,
        modified_regularity=modified_regularity,
        standard_min_curvature_radius=minimum_curvature_radius(standard),
        modified_min_curvature_radius=minimum_curvature_radius(modified),
        standard_radius_range=(float(np.min(standard_radii)), float(np.max(standard_radii))),
        modified_radius_range=(float(np.min(modified_radii)), float(np.max(modified_radii))),
    )
