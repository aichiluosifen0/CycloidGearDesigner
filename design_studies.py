import csv
import io
from dataclasses import dataclass, replace
from typing import Callable

from core import CycloidParameters, transmission_ratio
from modification import ModificationParameters
from ui.text_catalog import localize_error, localize_text, study_column_label
from verification.adaptive_case import (
    AdaptiveVerificationResult,
    run_adaptive_verification,
)


@dataclass(frozen=True)
class StudyCaseSpec:
    label: str
    parameters: CycloidParameters
    modification: ModificationParameters = ModificationParameters()


@dataclass(frozen=True)
class StudyCaseResult:
    label: str
    parameters: CycloidParameters
    modification: ModificationParameters
    verification: AdaptiveVerificationResult | None
    error: str | None = None

    @property
    def ratio(self) -> float:
        return transmission_ratio(self.parameters)


@dataclass(frozen=True)
class StudyReport:
    title: str
    target_chord_error: float
    pose_count: int
    contact_tolerance: float
    cases: tuple[StudyCaseResult, ...]


def build_default_study_cases(base: CycloidParameters) -> tuple[StudyCaseSpec, ...]:
    cases = []
    for eccentricity in (1.0, 1.2, 1.5, 1.8, 2.0):
        cases.append(
            StudyCaseSpec(
                label=f"B e={eccentricity:g}",
                parameters=replace(base, e=eccentricity),
            )
        )
    for pin_radius in (1.5, 2.0, 2.5, 3.0):
        cases.append(
            StudyCaseSpec(
                label=f"C rp={pin_radius:g}",
                parameters=replace(base, e=1.0, rp=pin_radius),
            )
        )
    for Zp, Zc in ((40, 39), (40, 38), (41, 39), (31, 29)):
        cases.append(
            StudyCaseSpec(
                label=f"D Zp={Zp},Zc={Zc}",
                parameters=replace(base, Zp=Zp, Zc=Zc, e=1.0),
            )
        )
    return tuple(cases)


def run_parameter_study(
    cases,
    title: str = "B/C/D parameter study",
    target_chord_error: float = 5e-4,
    pose_count: int = 37,
    contact_tolerance: float = 1e-3,
    general_bins: int = 64,
    progress_callback: Callable[[int, int, str], None] | None = None,
) -> StudyReport:
    cases = tuple(cases)
    results = []
    for index, case in enumerate(cases, start=1):
        if progress_callback is not None:
            progress_callback(index, len(cases), case.label)
        try:
            verification = run_adaptive_verification(
                case.parameters,
                case.modification,
                target_chord_error=target_chord_error,
                pose_count=pose_count,
                contact_tolerance=contact_tolerance,
                general_bins=general_bins,
            )
            error = None
        except Exception as exception:
            verification = None
            error = str(exception)
        results.append(
            StudyCaseResult(
                label=case.label,
                parameters=case.parameters,
                modification=case.modification,
                verification=verification,
                error=error,
            )
        )
    return StudyReport(
        title=title,
        target_chord_error=target_chord_error,
        pose_count=pose_count,
        contact_tolerance=contact_tolerance,
        cases=tuple(results),
    )


def study_rows(report: StudyReport) -> list[dict]:
    rows = []
    for case in report.cases:
        verification = case.verification
        row = {
            "case": case.label,
            "Zp": case.parameters.Zp,
            "Zc": case.parameters.Zc,
            "delta": case.parameters.delta,
            "ratio": case.ratio,
            "Rp_mm": case.parameters.Rp,
            "rp_mm": case.parameters.rp,
            "e_mm": case.parameters.e,
            "normal_offset_mm": case.modification.normal_offset,
            "radial_shift_mm": case.modification.radial_shift,
            "outer_diameter_mm": None,
            "min_radius_mm": None,
            "K1": None,
            "points": None,
            "measured_chord_error_mm": None,
            "sampling_converged": None,
            "closure_passes": None,
            "self_intersections": None,
            "offset_regular": None,
            "min_gap_mm": None,
            "max_gap_mm": None,
            "detection_resolution_mm": None,
            "classification": None,
            "error": case.error,
        }
        if verification is not None:
            row.update(
                {
                    "outer_diameter_mm": verification.outer_diameter,
                    "min_radius_mm": verification.minimum_radius,
                    "K1": verification.short_amplitude_ratio,
                    "points": verification.point_count,
                    "measured_chord_error_mm": verification.measured_chord_error,
                    "sampling_converged": verification.sampling_converged,
                    "closure_passes": verification.closure_passes,
                    "self_intersections": verification.self_intersection_count,
                    "offset_regular": verification.is_offset_regular,
                    "min_gap_mm": verification.min_gap,
                    "max_gap_mm": verification.max_gap,
                    "detection_resolution_mm": verification.detection_resolution,
                    "classification": verification.classification,
                }
            )
        rows.append(row)
    return rows


def _localized_rows(report: StudyReport, english: bool) -> list[dict]:
    rows = []
    for row in study_rows(report):
        localized = {}
        for column, value in row.items():
            if isinstance(value, str) and column == "error":
                value = localize_error(value, english)
            elif isinstance(value, str) and column == "classification":
                value = localize_text(value, english)
            localized[study_column_label(column, english)] = value
        rows.append(localized)
    return rows


def study_to_csv(report: StudyReport, english: bool = True) -> str:
    rows = _localized_rows(report, english)
    if not rows:
        return ""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


_MARKDOWN_COLUMNS = (
    "case",
    "Zp",
    "Zc",
    "ratio",
    "e_mm",
    "outer_diameter_mm",
    "K1",
    "min_gap_mm",
    "classification",
    "error",
)


def study_to_markdown(report: StudyReport, english: bool = True) -> str:
    header = " | ".join(
        study_column_label(column, english) for column in _MARKDOWN_COLUMNS
    )
    lines = [
        f"# {report.title}",
        "",
        f"- {localize_text('Target chord error', english)}: {report.target_chord_error:g} mm",
        f"- {localize_text('Poses', english)}: {report.pose_count}",
        f"- {localize_text('Contact tolerance', english)}: {report.contact_tolerance:g} mm",
        "",
        f"| {header} |",
        "|---|" + "---:|" * 7 + "---|---|",
    ]
    for case in report.cases:
        verification = case.verification
        if verification is None:
            error = localize_error(case.error, english) if case.error else case.error
            lines.append(
                f"| {case.label} | {case.parameters.Zp} | {case.parameters.Zc} | "
                f"{case.ratio:.6g} | {case.parameters.e:g} | - | - | - | - | {error} |"
            )
            continue
        classification = localize_text(verification.classification, english)
        lines.append(
            f"| {case.label} | {case.parameters.Zp} | {case.parameters.Zc} | "
            f"{case.ratio:.6g} | {case.parameters.e:g} | "
            f"{verification.outer_diameter:.4f} | {verification.short_amplitude_ratio:.4f} | "
            f"{verification.min_gap:.4e} | {classification} | - |"
        )
    return "\n".join(lines) + "\n"