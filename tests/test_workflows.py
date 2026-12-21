from dataclasses import replace

import pytest

from core import CycloidParameters
from design_studies import (
    StudyCaseSpec,
    build_default_study_cases,
    run_parameter_study,
    study_rows,
    study_to_csv,
    study_to_markdown,
)
from modification import ModificationParameters
from reverse_design import ReverseDesignConstraints, recommend_reverse_parameters
from verification.adaptive_case import run_adaptive_verification


def test_adaptive_verification_closes_and_locally_refines():
    parameters = replace(CycloidParameters(), e=1.0)
    result = run_adaptive_verification(
        parameters,
        ModificationParameters(),
        target_chord_error=1e-4,
        pose_count=13,
        contact_tolerance=5e-3,
    )
    assert result.sampling_converged
    assert result.is_offset_regular
    assert result.closure_passes
    assert result.self_intersection_count == 0
    assert result.classification == "contact"
    assert result.local_refinement_converged
    assert result.local_refined_gap == pytest.approx(0.0, abs=1e-6)
    assert result.measured_chord_error <= result.target_chord_error


def test_parameter_study_generates_csv_and_markdown():
    base = CycloidParameters()
    cases = (
        StudyCaseSpec("B e=1.0", replace(base, e=1.0)),
        StudyCaseSpec("B e=1.2", replace(base, e=1.2)),
        StudyCaseSpec("D Zp40 Zc38", replace(base, Zp=40, Zc=38, e=1.0)),
    )
    report = run_parameter_study(
        cases,
        target_chord_error=1e-3,
        pose_count=13,
        contact_tolerance=5e-3,
        general_bins=64,
    )
    assert len(report.cases) == 3
    assert all(case.verification is not None for case in report.cases)
    rows = study_rows(report)
    assert len(rows) == 3
    assert rows[2]["delta"] == 2
    csv_text = study_to_csv(report)
    markdown = study_to_markdown(report)
    assert "B e=1.0" in csv_text
    assert "D Zp40 Zc38" in markdown
    assert markdown.startswith("# B/C/D parameter study")


def test_default_bcd_study_definition_contains_all_groups():
    cases = build_default_study_cases(CycloidParameters())
    labels = [case.label for case in cases]
    assert len(cases) == 13
    assert any(label.startswith("B") for label in labels)
    assert any(label.startswith("C") for label in labels)
    assert any(label.startswith("D") for label in labels)


def test_reverse_design_returns_valid_constrained_candidate():
    constraints = ReverseDesignConstraints(
        target_ratio_abs=39.0,
        max_outer_diameter=120.0,
        tooth_differences=(1,),
        min_pin_count=20,
        max_pin_count=60,
    )
    result = recommend_reverse_parameters(constraints)
    assert result.candidates
    candidate = result.candidates[0]
    assert candidate.ratio == pytest.approx(-39.0)
    assert candidate.is_ratio_exact
    assert candidate.parameters.short_amplitude_ratio == pytest.approx(0.8)
    assert candidate.actual_outer_diameter == pytest.approx(120.0, abs=1e-6)
    assert candidate.self_intersection_count == 0
    assert candidate.is_regular
    assert candidate.is_usable
    assert any("不是唯一解" in warning for warning in result.warnings)


def test_reverse_design_reports_no_solution():
    constraints = ReverseDesignConstraints(
        target_ratio_abs=39.0,
        max_outer_diameter=120.0,
        tooth_differences=(1,),
        min_pin_count=10,
        max_pin_count=20,
        ratio_tolerance=0.001,
    )
    result = recommend_reverse_parameters(constraints)
    assert not result.candidates
    assert any("没有满足" in warning for warning in result.warnings)