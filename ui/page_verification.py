import numpy as np
import plotly.graph_objects as go
import streamlit as st

from core import analytic_closure_error
from design_studies import (
    build_default_study_cases,
    run_parameter_study,
    study_rows,
    study_to_csv,
    study_to_markdown,
)
from ui.components import build_design_computation
from ui.i18n import is_english, tr, translate_study_rows, translate_text, translate_texts
from verification import (
    check_pin_interference,
    check_profile_closure,
    check_self_intersections,
)
from verification.adaptive_case import run_adaptive_verification


def _fingerprint(computation, pose_count, tolerance):
    return (
        computation.parameters,
        computation.modification,
        st.session_state.sample_points,
        st.session_state.general_bins,
        pose_count,
        tolerance,
    )


def render():
    st.header(tr("数学验证", "Mathematical Verification"))
    computation = build_design_computation(
        st.session_state.parameters,
        st.session_state.modification,
        st.session_state.sample_points,
        st.session_state.general_bins,
    )
    points = computation.points
    closure_error = 0.0
    if computation.sample is not None:
        closure_error = analytic_closure_error(computation.effective_parameters)
    closure = check_profile_closure(
        points,
        tolerance=1e-6,
        analytic_closure_error=closure_error,
    )
    intersections = check_self_intersections(points, tolerance=1e-9)

    columns = st.columns(4)
    columns[0].metric(tr("闭合检查", "Closure Check"), tr("通过" if closure.passes else "未通过", "Pass" if closure.passes else "Fail"))
    columns[1].metric(tr("严格自交", "Strict Self-intersections"), intersections.intersection_count)
    columns[2].metric(tr("端点接缝", "Endpoint Seam"), f"{closure.endpoint_seam_length:.5f} mm")
    columns[3].metric(tr("采样点数", "Sample Count"), closure.point_count)

    if computation.regularity is not None:
        regularity = computation.regularity
        st.write(
            {
                tr("短幅系数比", "Short-amplitude Ratio"): regularity.short_amplitude_ratio,
                tr("短幅系数比检查通过", "Short-amplitude Ratio OK"): regularity.short_amplitude_ok,
                tr("S 范围", "S Range"): (regularity.S_min, regularity.S_max),
                tr("h 范围", "h Range"): (regularity.h_min, regularity.h_max),
                tr("h 变号次数", "h Sign Changes"): regularity.h_sign_changes,
                tr("正则性检查通过", "Regular"): regularity.is_regular,
            }
        )
        st.subheader(tr("曲率分布", "Curvature Distribution"))
        sample = computation.sample
        curvature = np.abs(sample.curvature)
        figure = go.Figure(
            go.Scatter(
                x=np.rad2deg(sample.phi),
                y=curvature,
                mode="lines",
                name="|κ|",
            )
        )
        figure.update_layout(
            template="plotly_white",
            xaxis_title=tr("包络参数 φ / degree", "Envelope Parameter φ / degree"),
            yaxis_title="|κ| / mm⁻¹",
            height=320,
        )
        figure.update_yaxes(type="log")
        st.plotly_chart(figure, width="stretch")
    else:
        general = computation.general
        st.subheader(tr("一般齿数差分支诊断", "General Tooth-count Difference Branch Diagnostics"))
        st.write(
            {
                tr("采样收敛", "Sampling Converged"): general.sampling_converged,
                tr("每网格采样数", "Samples per Bin"): general.samples_per_bin,
                tr("径向收敛变化", "Radial Convergence Change"): general.radial_convergence_change,
                tr("移距正则性检查通过", "Offset Regular"): general.is_offset_regular,
                tr("警告", "Warnings"): translate_texts(general.warnings),
            }
        )
        st.warning(tr("一般齿廓的闭合按旋转复制构造处理，仍需全周期间隙检查后才可作为候选。", "Closure of the general profile is constructed by rotational replication. A full-cycle clearance check is still required before it can be used as a candidate."))

    st.subheader(tr("全周期针齿干涉", "Full-cycle Pin Interference"))
    settings = st.columns(3)
    pose_count = settings[0].number_input(
        tr("运动姿态数", "Number of Motion Poses"),
        min_value=13,
        max_value=721,
        step=12,
        key="verification_poses",
    )
    contact_tolerance = settings[1].number_input(
        tr("接触容差 / mm", "Contact Tolerance / mm"),
        min_value=1e-6,
        max_value=0.1,
        step=1e-4,
        format="%.6f",
        key="contact_tolerance",
    )
    settings[2].metric(tr("轮廓误差估计", "Estimated Profile Error"), f"{computation.profile_chord_error:.3e} mm")
    if computation.profile_chord_error > contact_tolerance:
        st.warning(
            tr(
                "轮廓离散误差大于接触容差，当前采样不足以可靠分辨浅干涉；"
                "请提高标准齿廓采样点数或增大接触容差。",
                "The profile discretization error exceeds the contact tolerance; the current sampling "
                "cannot reliably resolve shallow interference. Increase the standard profile sample "
                "count or the contact tolerance.",
            )
        )
    fingerprint = _fingerprint(computation, pose_count, contact_tolerance)
    if st.button(tr("运行全周期检查", "Run Full-cycle Check"), type="primary"):
        with st.spinner(tr("正在计算全周期针齿间隙…", "Computing full-cycle pin clearance…")):
            result = check_pin_interference(
                computation.parameters,
                points,
                pose_count=int(pose_count),
                contact_tolerance=float(contact_tolerance),
                profile_chord_error=computation.profile_chord_error,
            )
            st.session_state.verification_result = result
            st.session_state.verification_fingerprint = fingerprint

    result = st.session_state.get("verification_result")
    if result is not None:
        if st.session_state.get("verification_fingerprint") != fingerprint:
            st.warning(tr("参数已变化，下方结果已过期，请重新运行。", "Parameters have changed. The results below are outdated; please run the check again."))
        else:
            status_columns = st.columns(5)
            status_columns[0].metric(tr("结论", "Conclusion"), translate_text(result.classification))
            status_columns[1].metric(tr("最小间隙", "Minimum Gap"), f"{result.min_gap:.6e} mm")
            status_columns[2].metric(tr("最大间隙", "Maximum Gap"), f"{result.max_gap:.6e} mm")
            status_columns[3].metric(
                tr("低于粗容差点数", "Points Below Coarse Tolerance"),
                result.total_interference_contacts,
            )
            status_columns[4].metric(
                tr("检测分辨率", "Detection Resolution"),
                f"{result.detection_resolution:.3e} mm",
            )
            st.caption(
                tr(
                    "分类结论使用包含轮廓误差的检测分辨率；"
                    "“低于粗容差点数”未按检测分辨率过滤，只用于观察分布。"
                    "结论不等同于接触强度合格。",
                    "Classification uses a detection resolution that includes profile error. "
                    "“Points Below Coarse Tolerance” is not filtered by detection resolution and "
                    "is only for inspecting the distribution. This conclusion does not imply "
                    "adequate contact strength.",
                )
            )

    st.subheader(tr("自适应轮廓与局部复核", "Adaptive Profile and Local Review"))
    adaptive_columns = st.columns(2)
    adaptive_target = adaptive_columns[0].number_input(
        tr("目标弦高误差 / mm", "Target Chord Error / mm"),
        min_value=1e-5,
        max_value=1e-2,
        value=1e-4,
        step=1e-5,
        format="%.6f",
        key="adaptive_target_error",
    )
    adaptive_columns[1].caption(
        tr("自动加密齿廓，并对最危险针齿位置执行局部参数搜索。", "Automatically refine the profile and perform a local parameter search at the most critical pin position.")
    )
    if st.button(tr("运行自适应复核", "Run Adaptive Review")):
        with st.spinner(tr("正在自适应加密并局部复核…", "Adaptively refining and performing local review…")):
            adaptive_result = run_adaptive_verification(
                st.session_state.parameters,
                st.session_state.modification,
                target_chord_error=float(adaptive_target),
                pose_count=int(pose_count),
                contact_tolerance=float(contact_tolerance),
                general_bins=st.session_state.general_bins,
            )
        adaptive_metrics = st.columns(5)
        adaptive_metrics[0].metric(tr("结论", "Conclusion"), translate_text(adaptive_result.classification))
        adaptive_metrics[1].metric(tr("点数", "Point Count"), adaptive_result.point_count)
        adaptive_metrics[2].metric(
            tr("实测弦高", "Measured Chord Error"),
            f"{adaptive_result.measured_chord_error:.3e} mm",
        )
        adaptive_metrics[3].metric(tr("最小间隙", "Minimum Gap"), f"{adaptive_result.min_gap:.3e} mm")
        adaptive_metrics[4].metric(
            tr("检测分辨率", "Detection Resolution"),
            f"{adaptive_result.detection_resolution:.3e} mm",
        )
        if adaptive_result.local_refined_gap is not None:
            st.caption(
                tr("局部复核间隙 ", "Locally Refined Gap ")
                + f"{adaptive_result.local_refined_gap:.6e} mm; "
                + tr("收敛=", "Converged=")
                + f"{adaptive_result.local_refinement_converged}"
            )
        for warning in adaptive_result.warnings:
            st.warning(translate_text(warning))

    with st.expander(tr("B/C/D 批量参数研究与自动报告", "B/C/D Batch Parameter Study and Automatic Report")):
        study_columns = st.columns(3)
        study_target = study_columns[0].number_input(
            tr("批量目标弦高 / mm", "Batch Target Chord Error / mm"),
            min_value=1e-5,
            max_value=5e-3,
            value=5e-4,
            step=1e-5,
            format="%.6f",
        )
        study_poses = study_columns[1].number_input(
            tr("批量姿态数", "Batch Pose Count"),
            min_value=13,
            max_value=181,
            value=37,
            step=12,
        )
        study_tolerance = study_columns[2].number_input(
            tr("批量接触容差 / mm", "Batch Contact Tolerance / mm"),
            min_value=1e-5,
            max_value=0.05,
            value=1e-3,
            step=1e-4,
            format="%.6f",
        )
        if st.button(tr("生成 B/C/D 研究", "Generate B/C/D Study")):
            progress = st.progress(0.0, text=tr("准备批量研究…", "Preparing batch study…"))

            def update_progress(index, total, label):
                progress.progress(index / total, text=f"{index}/{total} {translate_text(label)}")

            with st.spinner(tr("正在执行参数矩阵…", "Running parameter matrix…")):
                report = run_parameter_study(
                    build_default_study_cases(st.session_state.parameters),
                    title=tr("摆线轮 B/C/D 参数研究", "Cycloid B/C/D Parameter Study"),
                    target_chord_error=float(study_target),
                    pose_count=int(study_poses),
                    contact_tolerance=float(study_tolerance),
                    general_bins=st.session_state.general_bins,
                    progress_callback=update_progress,
                )
                progress.progress(1.0, text=tr("完成", "Complete"))
            st.session_state.study_report = report

        report = st.session_state.get("study_report")
        if report is not None:
            st.dataframe(translate_study_rows(study_rows(report)), width="stretch")
            download_columns = st.columns(2)
            download_columns[0].download_button(
                tr("下载研究 CSV", "Download Study CSV"),
                data=study_to_csv(report, english=is_english()).encode("utf-8-sig"),
                file_name="cycloid_bcd_study.csv",
                mime="text/csv",
                width="stretch",
            )
            download_columns[1].download_button(
                tr("下载研究 Markdown", "Download Study Markdown"),
                data=study_to_markdown(report, english=is_english()).encode("utf-8"),
                file_name="cycloid_bcd_study.md",
                mime="text/markdown",
                width="stretch",
            )