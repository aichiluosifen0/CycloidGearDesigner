from dataclasses import replace

import numpy as np
import pytest

from adaptive_sampling import adaptive_sample_profile
from core import (
    CycloidParameters,
    OutputPinParameters,
    analytic_closure_error,
    sample_profile,
)
from verification import (
    check_pin_interference,
    check_profile_closure,
    check_self_intersections,
    refine_pin_gap_at_pose,
    refine_pin_interference,
    validate_output_pin_motion,
)


V = replace(CycloidParameters(), e=1.0)


@pytest.fixture(scope="module")
def v_adaptive():
    return adaptive_sample_profile(V, target_chord_error=1e-4)


@pytest.fixture(scope="module")
def v_pin_interference(v_adaptive):
    return check_pin_interference(
        V,
        v_adaptive.sample.points,
        pose_count=73,
        contact_tolerance=5e-4,
        profile_chord_error=v_adaptive.estimated_max_chord_error,
    )


def test_v_profile_closure_passes_with_analytic_error(v_adaptive):
    result = check_profile_closure(
        v_adaptive.sample.points,
        tolerance=1e-6,
        analytic_closure_error=analytic_closure_error(V),
        max_adjacent_chord=0.1,
    )
    assert result.passes
    assert result.closure_error_source == "analytic"
    assert result.closure_error <= 1e-6
    assert result.duplicate_pair_count == 0
    assert result.max_chord <= 0.1
    assert 0.0 < result.endpoint_seam_length <= result.max_chord
    assert not result.abnormal_jump_indices


def test_duplicate_points_and_jump_checks_fail():
    duplicate_square = np.array(
        [
            [0.0, 0.0],
            [1.0, 0.0],
            [1.0, 0.0],
            [1.0, 1.0],
            [0.0, 1.0],
        ]
    )
    duplicate_result = check_profile_closure(duplicate_square, tolerance=1e-9)
    assert duplicate_result.duplicate_pair_count == 1
    assert not duplicate_result.passes

    jump_result = check_profile_closure(
        duplicate_square,
        tolerance=1e-6,
        analytic_closure_error=0.0,
        max_adjacent_chord=0.2,
    )
    assert jump_result.abnormal_jump_indices
    assert not jump_result.passes


def test_explicit_closing_endpoint_is_not_a_duplicate_or_unknown_seam():
    explicitly_closed_square = np.array(
        [
            [0.0, 0.0],
            [1.0, 0.0],
            [1.0, 1.0],
            [0.0, 1.0],
            [0.0, 0.0],
        ]
    )
    result = check_profile_closure(explicitly_closed_square, tolerance=1e-9)
    assert result.closing_point_repeated
    assert result.duplicate_pair_count == 0
    assert result.closure_error_source == "coincident_endpoints"
    assert result.closure_error == 0.0
    assert result.passes


def test_open_points_without_analytic_error_are_reported_as_unconfirmed():
    open_square = np.array(
        [
            [0.0, 0.0],
            [1.0, 0.0],
            [1.0, 1.0],
            [0.0, 1.0],
        ]
    )
    result = check_profile_closure(open_square, tolerance=1e-6)
    assert not result.closing_point_repeated
    assert result.closure_error is None
    assert result.closure_error_source == "unconfirmed"
    assert not result.passes


def test_self_intersection_detects_bowtie_and_accepts_simple_square():
    square = np.array(
        [
            [0.0, 0.0],
            [1.0, 0.0],
            [1.0, 1.0],
            [0.0, 1.0],
        ]
    )
    bowtie = np.array(
        [
            [0.0, 0.0],
            [1.0, 1.0],
            [0.0, 1.0],
            [1.0, 0.0],
        ]
    )
    assert check_self_intersections(square).intersection_count == 0
    bowtie_result = check_self_intersections(bowtie)
    assert bowtie_result.intersection_count == 1
    assert bowtie_result.has_self_intersection
    assert bowtie_result.pairs[0].first_edge == 0
    assert bowtie_result.pairs[0].second_edge == 2


def test_self_intersection_ignores_explicit_closure_and_consecutive_duplicate_points():
    explicit_square = np.array(
        [
            [0.0, 0.0],
            [1.0, 0.0],
            [1.0, 1.0],
            [0.0, 1.0],
            [0.0, 0.0],
        ]
    )
    explicit_result = check_self_intersections(explicit_square)
    assert explicit_result.intersection_count == 0
    assert explicit_result.normalized_closing_endpoint
    assert explicit_result.normalized_point_count == 4

    repeated_vertex = np.array(
        [
            [0.0, 0.0],
            [1.0, 0.0],
            [1.0, 0.0],
            [1.0, 1.0],
            [0.0, 1.0],
        ]
    )
    repeated_result = check_self_intersections(repeated_vertex)
    assert repeated_result.intersection_count == 0
    assert repeated_result.input_point_count == 5
    assert repeated_result.normalized_point_count == 4


def test_v_adaptive_profile_has_no_self_intersection(v_adaptive):
    result = check_self_intersections(v_adaptive.sample.points, tolerance=1e-9)
    assert result.intersection_count == 0
    assert not result.has_self_intersection


def test_v_all_pins_remain_in_discretized_contact_band(v_pin_interference):
    result = v_pin_interference
    assert result.is_clear
    assert result.total_interference_contacts == 0
    assert result.min_gap >= -result.contact_tolerance
    assert result.max_gap <= result.contact_tolerance
    assert result.profile_chord_error is not None
    assert result.detection_resolution == pytest.approx(
        result.contact_tolerance + result.profile_chord_error
    )
    assert result.classification == "contact"
    assert all(pose.contact_count == V.Zp for pose in result.poses)


def test_local_gap_refinement_removes_polyline_contact_bias(v_adaptive, v_pin_interference):
    local = refine_pin_gap_at_pose(
        V,
        v_adaptive.sample,
        v_pin_interference.min_gap_theta,
        v_pin_interference.min_gap_pin_index,
    )
    assert local.converged
    assert local.coarse_gap < 0.0
    assert local.refined_gap == pytest.approx(0.0, abs=1e-6)
    assert local.gap_change > 0.0
    assert local.coarse_segment_index >= 0


def test_local_gap_refinement_rejects_invalid_arguments(v_adaptive):
    with pytest.raises(ValueError, match="outside the pin range"):
        refine_pin_gap_at_pose(V, v_adaptive.sample, 0.0, V.Zp)
    with pytest.raises(ValueError, match="at least 5"):
        refine_pin_gap_at_pose(V, v_adaptive.sample, 0.0, 0, interior_points=4)
    with pytest.raises(ValueError, match="must be positive"):
        refine_pin_gap_at_pose(V, v_adaptive.sample, 0.0, 0, rounds=0)


def test_points_inside_enclosed_profile_are_signed_as_interference():
    parameters = CycloidParameters(Zp=4, Zc=3, Rp=50.0, rp=2.0, e=1.0)
    enclosing_square = np.array(
        [
            [-100.0, -100.0],
            [100.0, -100.0],
            [100.0, 100.0],
            [-100.0, 100.0],
        ]
    )
    result = check_pin_interference(
        parameters,
        enclosing_square,
        pose_count=3,
        contact_tolerance=0.05,
    )
    assert not result.is_clear
    assert result.total_interference_contacts == parameters.Zp * 3
    assert result.min_gap < -40.0
    assert all(pose.clearance_count == 0 for pose in result.poses)


def test_a_group_reports_severe_pin_interference():
    a_parameters = CycloidParameters()
    profile = sample_profile(a_parameters, 2048)
    result = check_pin_interference(
        a_parameters,
        profile.points,
        pose_count=37,
        contact_tolerance=0.05,
    )
    assert not result.is_clear
    assert result.total_interference_contacts > 0
    assert result.min_gap == pytest.approx(-3.870806329, abs=1e-6)
    assert result.min_gap_theta == pytest.approx(0.0)
    assert result.min_gap_pin_index == 0

    local = refine_pin_gap_at_pose(
        a_parameters,
        profile,
        result.min_gap_theta,
        result.min_gap_pin_index,
    )
    assert local.converged
    assert local.refined_gap < -3.8
    assert abs(local.refined_gap - local.coarse_gap) < 0.002


def test_output_pin_motion_clearance_for_valid_and_interfering_cases():
    output = OutputPinParameters(
        count=8,
        distribution_radius=25.0,
        pin_radius=4.0,
        roller_radius=6.0,
        hole_radius=7.25,
        phase=0.17,
    )
    valid = validate_output_pin_motion(V, output)
    assert valid.is_clear
    assert valid.is_ideal_center_motion
    assert valid.maximum_radius_error < 1e-12
    assert valid.minimum_surface_clearance == pytest.approx(0.25)

    interfering = validate_output_pin_motion(CycloidParameters(), output)
    assert not interfering.is_clear
    assert interfering.radial_clearance == pytest.approx(-0.25)
    assert interfering.minimum_surface_clearance == pytest.approx(-0.25)


def test_multilevel_pin_interference_refinement_converges_to_clear():
    result = refine_pin_interference(
        V,
        initial_target_chord_error=1e-3,
        minimum_target_chord_error=6e-5,
        max_levels=3,
        contact_tolerance=5e-4,
        pose_count=13,
        convergence_tolerance=5e-4,
    )
    assert len(result.levels) >= 2
    assert result.levels[0].point_count < result.levels[-1].point_count
    assert (
        result.levels[-1].target_chord_error
        < result.levels[0].target_chord_error
    )
    assert result.levels[0].detection_resolution > result.levels[-1].detection_resolution
    assert result.gap_converged
    assert result.final_level.sampling_converged
    assert result.final_level.is_clear
    assert result.final_level.min_gap >= -result.final_level.detection_resolution
    assert result.critical_local is not None
    assert result.critical_local.converged
    assert result.critical_local.refined_gap == pytest.approx(0.0, abs=1e-6)
    assert result.conclusion == "contact"


@pytest.mark.parametrize(
    "kwargs,match",
    [
        ({"max_levels": 0}, "must be positive"),
        (
            {
                "initial_target_chord_error": 1e-5,
                "minimum_target_chord_error": 1e-4,
            },
            "must be at least",
        ),
    ],
)
def test_invalid_refinement_settings_are_rejected(kwargs, match):
    with pytest.raises(ValueError, match=match):
        refine_pin_interference(V, **kwargs)
