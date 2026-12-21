import numpy as np
import pytest

from core import CycloidParameters, rotate
from general_profile import generate_general_profile
from verification import check_pin_interference, check_self_intersections


VALID_COMBINATIONS = [
    (40, 38),
    (41, 39),
    (40, 37),
    (31, 29),
]


def make_parameters(combination):
    return CycloidParameters(
        Zp=combination[0],
        Zc=combination[1],
        Rp=50.0,
        rp=2.0,
        e=1.0,
    )


@pytest.mark.parametrize("combination", VALID_COMBINATIONS)
def test_general_profile_is_regular_closed_and_has_expected_tooth_count(combination):
    parameters = make_parameters(combination)
    result = generate_general_profile(parameters, bins_per_tooth=128, samples_per_bin=4)
    assert result.parameters == parameters
    assert result.point_count == parameters.Zc * result.bins_per_tooth
    assert result.missing_phase_bin_count == 0
    assert result.is_offset_regular
    assert result.sampling_converged
    assert result.is_usable_candidate
    assert result.samples_per_bin >= 4
    assert result.sample_levels >= 1
    assert result.radial_convergence_change is not None
    assert result.polyline_sagitta_estimate > 0.0
    assert all(branch.is_offset_regular for branch in result.branches)
    assert len(result.branches) == parameters.delta
    assert result.angular_resolution == pytest.approx(
        2.0 * np.pi / parameters.Zc / result.bins_per_tooth
    )
    assert result.seam_length < 0.2
    assert check_self_intersections(result.points).intersection_count == 0


@pytest.mark.parametrize("combination", VALID_COMBINATIONS)
def test_general_profile_has_exact_tooth_pitch_symmetry(combination):
    parameters = make_parameters(combination)
    result = generate_general_profile(parameters, bins_per_tooth=128)
    bins = result.bins_per_tooth
    first_tooth = result.points[:bins]
    second_tooth = result.points[bins : 2 * bins]
    pitch = 2.0 * np.pi / parameters.Zc
    np.testing.assert_allclose(
        rotate(first_tooth, pitch),
        second_tooth,
        atol=1e-12,
    )


@pytest.mark.parametrize("combination", VALID_COMBINATIONS)
def test_general_profile_passes_initial_full_cycle_clearance_check(combination):
    parameters = make_parameters(combination)
    result = generate_general_profile(parameters, bins_per_tooth=128)
    clearance = check_pin_interference(
        parameters,
        result.points,
        pose_count=37,
        contact_tolerance=2e-3,
        profile_chord_error=result.polyline_sagitta_estimate,
    )
    assert clearance.total_interference_contacts == 0
    assert clearance.min_gap >= -2e-3
    assert clearance.max_gap > 0.5
    assert clearance.classification == "contact"
    assert all(pose.min_gap <= 2e-3 for pose in clearance.poses)


def test_general_profile_resolution_converges_between_grids():
    parameters = make_parameters((40, 38))
    coarse = generate_general_profile(parameters, bins_per_tooth=128)
    fine = generate_general_profile(parameters, bins_per_tooth=256)
    assert coarse.sampling_converged
    assert fine.sampling_converged
    assert fine.point_count == 2 * coarse.point_count
    assert fine.radius_range[0] == pytest.approx(47.0, abs=1e-10)
    assert 0.0 < fine.radius_range[1] - coarse.radius_range[1] < 0.05


def test_general_profile_auto_density_handles_previously_false_envelope():
    parameters = CycloidParameters(
        Zp=45,
        Zc=43,
        Rp=50.0,
        rp=2.0,
        e=2.0,
    )
    result = generate_general_profile(
        parameters,
        bins_per_tooth=128,
        samples_per_bin=4,
    )
    assert result.sampling_converged
    assert result.is_usable_candidate
    assert result.samples_per_bin > 4
    clearance = check_pin_interference(
        parameters,
        result.points,
        pose_count=37,
        contact_tolerance=5e-3,
        profile_chord_error=result.polyline_sagitta_estimate,
    )
    assert clearance.total_interference_contacts == 0
    assert clearance.min_gap >= -5e-3
    assert clearance.classification == "contact"
    assert all(pose.min_gap <= 5e-3 for pose in clearance.poses)


def test_general_profile_rejects_delta_one_and_invalid_resolution():
    standard = CycloidParameters(e=1.0)
    with pytest.raises(ValueError, match="Delta=1"):
        generate_general_profile(standard)
    with pytest.raises(ValueError, match="at least 32"):
        generate_general_profile(make_parameters((40, 38)), bins_per_tooth=16)
    with pytest.raises(ValueError, match="at least 2"):
        generate_general_profile(
            make_parameters((40, 38)),
            samples_per_bin=1,
        )


def test_general_profile_reports_branch_singularity():
    parameters = make_parameters((40, 38))
    parameters = CycloidParameters(
        Zp=parameters.Zp,
        Zc=parameters.Zc,
        Rp=parameters.Rp,
        rp=parameters.rp,
        e=3.0,
    )
    result = generate_general_profile(parameters, bins_per_tooth=128)
    assert not result.is_offset_regular
    assert not result.is_usable_candidate
    assert result.warnings
    assert any(branch.h_sign_changes > 0 for branch in result.branches)
