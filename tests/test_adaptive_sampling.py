from dataclasses import replace

import numpy as np
import pytest

from adaptive_sampling import adaptive_sample_profile
from core import CycloidParameters, evaluate_profile


V = replace(CycloidParameters(), e=1.0)


def test_adaptive_sampling_meets_target_and_preserves_envelope():
    result = adaptive_sample_profile(V, target_chord_error=1e-3)
    assert result.converged
    assert result.final_segments > result.initial_segments
    assert result.final_segments == len(result.sample.points)
    assert result.estimated_max_chord_error <= 1e-3
    assert result.max_depth_hits == 0

    radius_residual = (
        np.linalg.norm(result.sample.points - result.sample.pin_center_locus, axis=-1)
        - V.rp
    )
    orthogonality = np.einsum(
        "...i,...i->...",
        result.sample.points - result.sample.pin_center_locus,
        result.sample.locus_derivative,
    )
    assert np.max(np.abs(radius_residual)) < 1e-12
    assert np.max(np.abs(orthogonality)) < 1e-9


def test_finer_tolerance_increases_point_count_and_reduces_error():
    coarse = adaptive_sample_profile(V, target_chord_error=2e-3)
    fine = adaptive_sample_profile(V, target_chord_error=2e-4)
    assert fine.final_segments > coarse.final_segments
    assert fine.estimated_max_chord_error < coarse.estimated_max_chord_error
    assert fine.converged and coarse.converged


def test_max_chord_constraint_is_enforced():
    maximum_chord = 0.06
    result = adaptive_sample_profile(
        V,
        target_chord_error=1e-3,
        max_chord=maximum_chord,
    )
    assert result.max_final_chord <= maximum_chord + 1e-12
    assert result.converged


def test_sampling_result_parameters_are_the_same_as_evaluated_profile():
    result = adaptive_sample_profile(V, target_chord_error=1e-3)
    evaluated = evaluate_profile(result.sample.phi, V)
    np.testing.assert_allclose(result.sample.points, evaluated.points, atol=1e-14)


def test_max_segments_is_a_hard_limit():
    limit = 101
    result = adaptive_sample_profile(
        V,
        target_chord_error=1e-9,
        initial_segments=100,
        max_segments=limit,
    )
    assert result.final_segments <= limit
    assert result.max_segment_limit_hits > 0
    assert not result.converged


def test_max_depth_and_turning_angle_limits_are_reported_and_applied():
    depth_limited = adaptive_sample_profile(
        V,
        target_chord_error=1e-9,
        initial_segments=100,
        max_depth=1,
        max_segments=1000,
    )
    assert depth_limited.max_depth_hits > 0
    assert depth_limited.final_segments <= 200
    assert not depth_limited.converged

    turning_limit = 0.01
    turning_limited = adaptive_sample_profile(
        V,
        target_chord_error=1e-3,
        max_turning_angle=turning_limit,
    )
    assert turning_limited.max_final_turning_angle <= turning_limit + 1e-12


def test_a_group_offset_sign_change_prevents_convergence():
    parameters = replace(V, e=1.5)
    result = adaptive_sample_profile(
        parameters,
        target_chord_error=1e-2,
        max_segments=20000,
    )
    assert result.offset_sign_change_intervals > 0
    assert not result.converged


@pytest.mark.parametrize(
    "kwargs,match",
    [
        ({"target_chord_error": 0.0}, "finite and positive"),
        ({"target_chord_error": 1e-3, "max_depth": 0}, "between 1 and 30"),
        ({"target_chord_error": 1e-3, "max_segments": 100}, "must exceed"),
    ],
)
def test_invalid_sampling_settings_are_rejected(kwargs, match):
    with pytest.raises(ValueError, match=match):
        adaptive_sample_profile(V, **kwargs)
