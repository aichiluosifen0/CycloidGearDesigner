from dataclasses import dataclass
from numbers import Integral, Real

import numpy as np

from core import CycloidParameters, assess_regularity, sample_profile, transmission_ratio
from general_profile import generate_general_profile
from verification import check_self_intersections


@dataclass(frozen=True)
class ReverseDesignConstraints:
    target_ratio_abs: float
    max_outer_diameter: float
    target_K1: float = 0.8
    pin_radius_ratio: float = 0.04
    tooth_differences: tuple[int, ...] = (1, 2, 3)
    min_pin_count: int = 6
    max_pin_count: int = 120
    ratio_tolerance: float = 0.005
    max_validated_candidates: int = 12

    def __post_init__(self):
        for name in (
            "target_ratio_abs",
            "max_outer_diameter",
            "target_K1",
            "pin_radius_ratio",
            "ratio_tolerance",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Real):
                raise TypeError(f"{name} must be a real number")
            value = float(value)
            if not np.isfinite(value) or value <= 0.0:
                raise ValueError(f"{name} must be finite and positive")
            object.__setattr__(self, name, value)
        if not 0.0 < self.target_K1 < 1.0:
            raise ValueError("target_K1 must be between 0 and 1")
        if not 0.0 < self.pin_radius_ratio < 0.5:
            raise ValueError("pin_radius_ratio must be between 0 and 0.5")
        if not isinstance(self.tooth_differences, tuple) or not self.tooth_differences:
            raise TypeError("tooth_differences must be a non-empty tuple")
        for delta in self.tooth_differences:
            if isinstance(delta, bool) or not isinstance(delta, Integral) or delta < 1:
                raise ValueError("tooth differences must be positive integers")
        object.__setattr__(
            self,
            "tooth_differences",
            tuple(int(delta) for delta in self.tooth_differences),
        )
        for name in ("min_pin_count", "max_pin_count", "max_validated_candidates"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Integral):
                raise TypeError(f"{name} must be an integer")
            if value < 3:
                raise ValueError(f"{name} must be at least 3")
            object.__setattr__(self, name, int(value))
        if self.max_pin_count <= self.min_pin_count:
            raise ValueError("max_pin_count must exceed min_pin_count")


@dataclass(frozen=True)
class ReverseCandidate:
    label: str
    parameters: CycloidParameters
    ratio: float
    ratio_error: float
    estimated_outer_diameter: float
    actual_outer_diameter: float | None
    minimum_radius: float | None
    is_ratio_exact: bool
    is_regular: bool
    self_intersection_count: int | None
    is_usable: bool
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class ReverseDesignResult:
    constraints: ReverseDesignConstraints
    candidates: tuple[ReverseCandidate, ...]
    assumptions: tuple[str, ...]
    warnings: tuple[str, ...]


def recommend_reverse_parameters(
    constraints: ReverseDesignConstraints,
    thickness: float = 8.0,
    validate_geometry: bool = True,
) -> ReverseDesignResult:
    if isinstance(thickness, bool) or not isinstance(thickness, Real):
        raise TypeError("thickness must be a real number")
    thickness = float(thickness)
    if not np.isfinite(thickness) or thickness <= 0.0:
        raise ValueError("thickness must be finite and positive")
    raw_candidates = []
    target = constraints.target_ratio_abs
    for delta in constraints.tooth_differences:
        for Zp in range(constraints.min_pin_count, constraints.max_pin_count + 1):
            Zc = Zp - delta
            if Zc < 3:
                continue
            ratio = Zc / delta
            ratio_error = abs(ratio - target) / target
            if ratio_error > constraints.ratio_tolerance:
                continue
            K1 = constraints.target_K1
            denominator = 1.0 + K1 / Zp - constraints.pin_radius_ratio
            Rp = constraints.max_outer_diameter / 2.0 / denominator
            rp = constraints.pin_radius_ratio * Rp
            e = K1 * Rp / Zp
            try:
                parameters = CycloidParameters(
                    Zp=Zp,
                    Zc=Zc,
                    Rp=Rp,
                    rp=rp,
                    e=e,
                    B=thickness,
                )
            except (TypeError, ValueError):
                continue
            raw_candidates.append(
                (
                    ratio_error,
                    ratio == target,
                    parameters,
                    constraints.max_outer_diameter,
                )
            )
    raw_candidates.sort(key=lambda item: (not item[1], item[0], item[2].Zp))
    raw_candidates = raw_candidates[: constraints.max_validated_candidates]

    candidates = []
    for ratio_error, exact, parameters, estimated_outer in raw_candidates:
        warnings = []
        actual_outer = None
        minimum_radius = None
        self_intersections = None
        is_regular = False
        try:
            if parameters.delta == 1:
                sample = sample_profile(parameters, 2048)
                regularity = assess_regularity(sample, parameters)
                is_regular = regularity.is_regular and regularity.short_amplitude_ok
                points = sample.points
                if not is_regular:
                    warnings.append("S/h 正则性初检未通过")
            else:
                general = generate_general_profile(
                    parameters,
                    bins_per_tooth=64,
                    samples_per_bin=4,
                )
                is_regular = general.is_usable_candidate
                points = general.points
                warnings.extend(general.warnings)
                if not general.sampling_converged:
                    warnings.append("一般齿廓密度未收敛")
            if validate_geometry:
                radii = np.linalg.norm(points, axis=-1)
                actual_outer = float(2.0 * np.max(radii))
                minimum_radius = float(np.min(radii))
                intersections = check_self_intersections(points)
                self_intersections = intersections.intersection_count
                if self_intersections:
                    warnings.append("齿廓存在自交")
                if actual_outer > constraints.max_outer_diameter + 1e-6:
                    warnings.append("实际外径超过约束")
            is_usable = bool(
                is_regular
                and (self_intersections is None or self_intersections == 0)
                and (
                    actual_outer is None
                    or actual_outer <= constraints.max_outer_diameter + 1e-6
                )
            )
        except Exception as error:
            warnings.append(str(error))
            is_usable = False
        candidates.append(
            ReverseCandidate(
                label=(
                    f"Zp={parameters.Zp}, Zc={parameters.Zc}, "
                    f"e={parameters.e:.4f}, Rp={parameters.Rp:.3f}"
                ),
                parameters=parameters,
                ratio=transmission_ratio(parameters),
                ratio_error=float(ratio_error),
                estimated_outer_diameter=float(estimated_outer),
                actual_outer_diameter=actual_outer,
                minimum_radius=minimum_radius,
                is_ratio_exact=bool(exact),
                is_regular=bool(is_regular),
                self_intersection_count=self_intersections,
                is_usable=is_usable,
                warnings=tuple(warnings),
            )
        )
    candidates.sort(
        key=lambda candidate: (
            not candidate.is_usable,
            not candidate.is_ratio_exact,
            candidate.ratio_error,
            candidate.actual_outer_diameter or candidate.estimated_outer_diameter,
        )
    )
    warnings = [
        "反向设计是欠约束问题，结果不是唯一解。",
        "候选外径按 Rp+e-rp 的解析近似确定尺寸，再按实际轮廓筛选。",
        "额定转矩、接触强度、轴承寿命和制造公差未参与推荐。",
    ]
    if not candidates:
        warnings.append("没有满足齿数范围、齿数差和传动比容差的候选。")
    return ReverseDesignResult(
        constraints=constraints,
        candidates=tuple(candidates),
        assumptions=(
            f"目标短幅系数 K1={constraints.target_K1:g}",
            f"针半径比 rp/Rp={constraints.pin_radius_ratio:g}",
            "优先选择传动比精确且几何初检通过的候选",
        ),
        warnings=tuple(warnings),
    )