from dataclasses import replace

import numpy as np
import pytest

from core import (
    CycloidParameters,
    OutputPinParameters,
    analytic_closure_error,
    assess_regularity,
    disc_angle,
    disc_center,
    disc_to_fixed,
    evaluate_profile,
    fixed_to_disc,
    minimum_curvature_radius,
    output_hole_centers,
    output_pin_angles,
    output_pin_centers,
    output_pin_centers_disc,
    output_radial_clearance,
    output_speed_rpm,
    pin_angles,
    pin_centers_disc,
    rotational_period_error,
    rotate,
    sample_profile,
    transmission_ratio,
    unit_vector,
)


A = CycloidParameters()
V = replace(A, e=1.0)


@pytest.fixture(scope="module")
def dense_a():
    return sample_profile(A, 200000)


@pytest.fixture(scope="module")
def dense_v():
    return sample_profile(V, 200000)


@pytest.mark.parametrize("parameters", [A, V], ids=["A", "V"])
def test_transmission(parameters):
    assert transmission_ratio(parameters) == pytest.approx(-39.0)
    assert output_speed_rpm(1500.0, parameters) == pytest.approx(-1500.0 / 39.0)
    theta = np.linspace(-2.0 * np.pi, 2.0 * np.pi, 101)
    np.testing.assert_allclose(disc_angle(theta, parameters), -theta / 39.0, atol=1e-14)
    np.testing.assert_allclose(np.linalg.norm(disc_center(theta, parameters), axis=-1), parameters.e)


@pytest.mark.parametrize("parameters", [A, V], ids=["A", "V"])
def test_envelope_and_closure(parameters):
    sample = sample_profile(parameters, 2048)
    radius_residual = np.linalg.norm(sample.points - sample.pin_center_locus, axis=-1) - parameters.rp
    orthogonality_residual = np.einsum(
        "...i,...i->...",
        sample.points - sample.pin_center_locus,
        sample.locus_derivative,
    )
    assert np.max(np.abs(radius_residual)) < 1e-12
    assert np.max(np.abs(orthogonality_residual)) < 1e-9
    assert analytic_closure_error(parameters) < 1e-9


def test_a_is_a_failure_diagnostic_case(dense_a):
    regularity = assess_regularity(dense_a, A)
    assert regularity.short_amplitude_ratio == pytest.approx(1.2)
    assert not regularity.short_amplitude_ok
    assert not regularity.is_regular
    assert regularity.S_min == pytest.approx(10.0, abs=1e-10)
    assert regularity.S_max == pytest.approx(110.0, abs=1e-10)
    assert regularity.h_min == pytest.approx(-46.0, abs=1e-10)
    assert regularity.h_max == pytest.approx(0.595041322, abs=1e-8)
    assert regularity.h_sign_changes == 78
    assert minimum_curvature_radius(dense_a) < 1e-3


def test_a_profile_reference_values():
    sample = sample_profile(A, 2048)
    radii = np.linalg.norm(sample.points, axis=-1)
    assert np.min(radii) == pytest.approx(48.534777311, abs=1e-8)
    assert np.max(radii) == pytest.approx(50.5, abs=1e-12)
    assert 2.0 * np.max(radii) == pytest.approx(101.0, abs=1e-12)


def test_v_is_regular_and_matches_reference_values(dense_v):
    regularity = assess_regularity(dense_v, V)
    assert regularity.short_amplitude_ratio == pytest.approx(0.8)
    assert regularity.short_amplitude_ok
    assert regularity.is_regular
    assert regularity.S_min == pytest.approx(10.0, abs=1e-10)
    assert regularity.S_max == pytest.approx(90.0, abs=1e-10)
    assert regularity.h_min == pytest.approx(0.460650426, abs=1e-8)
    assert regularity.h_max == pytest.approx(32.0, abs=1e-10)
    assert regularity.h_sign_changes == 0
    assert minimum_curvature_radius(dense_v) == pytest.approx(1.708170164, abs=1e-8)


def test_v_profile_dimensions_and_rotational_period():
    sample = sample_profile(V, 2048)
    radii = np.linalg.norm(sample.points, axis=-1)
    assert np.min(radii) == pytest.approx(47.0, abs=1e-12)
    assert np.max(radii) == pytest.approx(49.0, abs=1e-12)
    assert 2.0 * np.max(radii) == pytest.approx(98.0, abs=1e-12)
    assert rotational_period_error(V) < 1e-9


def test_profile_derivative_matches_finite_difference():
    phi = np.arange(256, dtype=float) * (2.0 * np.pi / 256)
    step = 1e-6
    sample = evaluate_profile(phi, V)
    finite_difference = (
        evaluate_profile(phi + step, V).points - evaluate_profile(phi - step, V).points
    ) / (2.0 * step)
    np.testing.assert_allclose(finite_difference, sample.profile_derivative, rtol=1e-6, atol=1e-4)


def test_coordinate_transform_roundtrip():
    theta = np.linspace(0.0, 2.0 * np.pi, 361)
    angles = np.linspace(0.0, 2.0 * np.pi, theta.size, endpoint=False)
    local = np.column_stack((20.0 * np.cos(angles), 20.0 * np.sin(angles)))
    fixed = disc_to_fixed(local, theta, V)
    recovered = fixed_to_disc(fixed, theta, V)
    np.testing.assert_allclose(recovered, local, atol=1e-12)


def test_all_pin_contact_relations_follow_real_kinematics():
    theta = np.linspace(0.0, 2.0 * np.pi, 37)
    phi = pin_angles(V)[None, :] + theta[:, None] / V.Zc
    sample = evaluate_profile(phi, V)
    moving_pin_centers = pin_centers_disc(theta, V)
    np.testing.assert_allclose(sample.pin_center_locus, moving_pin_centers, atol=1e-12)

    contact_offset = sample.points - moving_pin_centers
    np.testing.assert_allclose(np.linalg.norm(contact_offset, axis=-1), V.rp, atol=1e-12)
    orthogonality = np.einsum("...i,...i->...", contact_offset, sample.locus_derivative)
    np.testing.assert_allclose(orthogonality, 0.0, atol=1e-9)


def test_output_pin_relative_motion_and_clearance():
    output = OutputPinParameters(
        count=8,
        distribution_radius=25.0,
        pin_radius=4.0,
        roller_radius=6.0,
        hole_radius=7.25,
        phase=0.17,
    )
    theta = np.linspace(0.0, 2.0 * np.pi, 361)
    pins = output_pin_centers(theta, V, output)
    holes = output_hole_centers(theta, V, output)
    np.testing.assert_allclose(np.linalg.norm(holes - pins, axis=-1), V.e, atol=1e-12)

    pins_disc = output_pin_centers_disc(theta, V, output)
    holes_disc = output.distribution_radius * unit_vector(output_pin_angles(output))
    np.testing.assert_allclose(np.linalg.norm(pins_disc - holes_disc, axis=-1), V.e, atol=1e-12)

    independently_transformed = rotate(
        pins - disc_center(theta, V)[:, None, :],
        -disc_angle(theta, V)[:, None],
    )
    np.testing.assert_allclose(pins_disc, independently_transformed, atol=1e-12)
    assert output_radial_clearance(V, output) == pytest.approx(0.25)


def test_general_tooth_difference_profile_is_explicitly_unsupported():
    parameters = replace(A, Zc=38)
    assert transmission_ratio(parameters) == pytest.approx(-19.0)
    with pytest.raises(NotImplementedError, match="Zp - Zc == 1"):
        sample_profile(parameters)


def _proper_self_intersection_count(points, segment_count=720):
    indices = np.linspace(0, len(points) - 1, segment_count, endpoint=False, dtype=int)
    polyline = points[indices]

    def orientation(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    count = 0
    for i in range(segment_count):
        a = polyline[i]
        b = polyline[(i + 1) % segment_count]
        for j in range(i + 1, segment_count):
            if j == i + 1 or (i == 0 and j == segment_count - 1):
                continue
            c = polyline[j]
            d = polyline[(j + 1) % segment_count]
            if (
                orientation(a, b, c) * orientation(a, b, d) < -1e-10
                and orientation(c, d, a) * orientation(c, d, b) < -1e-10
            ):
                count += 1
    return count


def test_v_profile_has_no_proper_self_intersection():
    sample = sample_profile(V, 2048)
    assert _proper_self_intersection_count(sample.points) == 0
