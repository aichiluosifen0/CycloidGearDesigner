from dataclasses import replace

import numpy as np
import pytest

from adaptive_sampling import adaptive_sample_profile
from core import CycloidParameters
from modification import (
    ModificationParameters,
    compare_modified_profile,
    effective_parameters,
    sample_modified_profile,
)
from verification import check_pin_interference


V = replace(CycloidParameters(), e=1.0)


def test_zero_modification_is_identical_to_standard_profile():
    modification = ModificationParameters()
    comparison = compare_modified_profile(V, modification, num_points=2048)
    assert comparison.effective_parameters == V
    np.testing.assert_allclose(
        comparison.modified_sample.points,
        comparison.standard_sample.points,
        atol=0.0,
    )
    assert comparison.modified_radius_range == comparison.standard_radius_range
    assert comparison.modified_min_curvature_radius == pytest.approx(
        comparison.standard_min_curvature_radius
    )


def test_isometric_offset_sign_controls_material_direction():
    inward = ModificationParameters(normal_offset=-0.05)
    outward = ModificationParameters(normal_offset=+0.05)
    inward_comparison = compare_modified_profile(V, inward, num_points=2048)
    outward_comparison = compare_modified_profile(V, outward, num_points=2048)

    assert inward.equivalent_pin_radius_change == pytest.approx(0.05)
    assert inward_comparison.effective_parameters.rp == pytest.approx(V.rp + 0.05)
    assert outward_comparison.effective_parameters.rp == pytest.approx(V.rp - 0.05)
    assert inward_comparison.modified_radius_range == pytest.approx((46.95, 48.95))
    assert outward_comparison.modified_radius_range == pytest.approx((47.05, 49.05))
    assert inward_comparison.modified_regularity.is_regular
    assert outward_comparison.modified_regularity.is_regular
    assert (
        outward_comparison.modified_min_curvature_radius
        > inward_comparison.modified_min_curvature_radius
    )


def test_radial_shift_changes_pin_circle_without_coordinate_scaling():
    modification = ModificationParameters(radial_shift=0.1)
    comparison = compare_modified_profile(V, modification, num_points=2048)
    assert comparison.effective_parameters.Rp == pytest.approx(V.Rp + 0.1)
    assert comparison.effective_parameters.rp == pytest.approx(V.rp)
    assert not np.allclose(
        comparison.modified_sample.points,
        comparison.standard_sample.points,
    )
    assert comparison.modified_sample.points.shape == comparison.standard_sample.points.shape

    profile = sample_modified_profile(V, modification, num_points=8192)
    real_pin_result = check_pin_interference(
        V,
        profile.points,
        pose_count=13,
        contact_tolerance=0.005,
    )
    assert not real_pin_result.is_clear
    assert real_pin_result.min_gap < -0.05


def test_large_isometric_offset_detects_offset_singularity():
    modification = ModificationParameters(normal_offset=-2.0)
    comparison = compare_modified_profile(V, modification, num_points=200000)
    assert comparison.effective_parameters.rp == pytest.approx(4.0)
    assert comparison.modified_regularity.h_min < 0.0
    assert not comparison.modified_regularity.is_regular


def test_real_pin_clearance_uses_modified_profile_but_original_pins():
    clearance = ModificationParameters(normal_offset=-0.05)
    interference = ModificationParameters(normal_offset=+0.05)
    clearance_profile = adaptive_sample_profile(
        effective_parameters(V, clearance),
        target_chord_error=1e-4,
    )
    interference_profile = adaptive_sample_profile(
        effective_parameters(V, interference),
        target_chord_error=1e-4,
    )

    clearance_result = check_pin_interference(
        V,
        clearance_profile.sample.points,
        pose_count=13,
        contact_tolerance=1e-4,
        profile_chord_error=clearance_profile.estimated_max_chord_error,
    )
    interference_result = check_pin_interference(
        V,
        interference_profile.sample.points,
        pose_count=13,
        contact_tolerance=1e-4,
        profile_chord_error=interference_profile.estimated_max_chord_error,
    )
    assert clearance_result.classification == "clear"
    assert clearance_result.min_gap == pytest.approx(0.05, abs=2e-4)
    assert interference_result.classification == "interference"
    assert interference_result.min_gap == pytest.approx(-0.05, abs=2e-4)


@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf])
def test_non_finite_modification_values_are_rejected(value):
    with pytest.raises(ValueError, match="finite"):
        ModificationParameters(normal_offset=value)
