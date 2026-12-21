from dataclasses import replace

import streamlit as st

from core import CycloidParameters, transmission_ratio
from ui.components import (
    apply_parameters,
    build_design_computation,
    model_3d_figure,
    profile_figure,
    render_recovery,
)
from ui.i18n import tr, translate_error, translate_text


def _load_valid_baseline():
    apply_parameters(replace(CycloidParameters(), e=1.0))


def _load_default_diagnostic():
    apply_parameters(CycloidParameters())


def render():
    if st.session_state.state_errors:
        st.error(
            tr(
                "设计参数未通过检查，右侧模型仍按上一次有效的几何参数显示。"
                "可以直接修改左侧输入，或返回上一步后重新设计。",
                "Design parameters failed validation. The model still shows the last valid geometry. "
                "Edit the inputs on the left, or return to the previous step and redesign.",
            )
        )
        for error in st.session_state.state_errors:
            st.caption(f"- {error}")
        render_recovery("workspace_restore")

    parameter_column, view_column = st.columns([1.0, 2.25], gap="medium")

    with parameter_column:
        with st.container(border=True):
            st.subheader(tr("设计参数", "Design Parameters"))
            st.caption(tr("修改后右侧模型自动重新计算", "The model recalculates automatically when inputs change"))
            with st.expander(tr("几何参数", "Geometry Parameters"), expanded=True):
                st.number_input(
                    tr("针齿数 Zp", "Number of pins Zp"), min_value=3, max_value=500, step=1, key="in_Zp"
                )
                st.number_input(
                    tr("摆线轮齿数 Zc", "Number of cycloid disc teeth Zc"), min_value=3, max_value=499, step=1, key="in_Zc"
                )
                st.number_input(
                    tr("分布圆半径 Rp / mm", "Pitch circle radius Rp / mm"),
                    min_value=1.0,
                    max_value=5000.0,
                    step=1.0,
                    key="in_Rp",
                )
                st.number_input(
                    tr("针齿半径 rp / mm", "Pin radius rp / mm"),
                    min_value=0.1,
                    max_value=100.0,
                    step=0.1,
                    key="in_rp",
                )
                st.number_input(
                    tr("偏心距 e / mm", "Eccentricity e / mm"),
                    min_value=0.001,
                    max_value=100.0,
                    step=0.1,
                    key="in_e",
                )
                st.number_input(
                    tr("盘厚 B / mm", "Disc thickness B / mm"),
                    min_value=0.1,
                    max_value=500.0,
                    step=1.0,
                    key="in_B",
                )
            with st.expander(tr("修形参数", "Modification Parameters"), expanded=False):
                st.number_input(
                    tr("等距修形量 δn / mm", "Normal offset δn / mm"),
                    min_value=-20.0,
                    max_value=20.0,
                    step=0.01,
                    key="in_normal_offset",
                )
                st.number_input(
                    tr("径向移距 ΔRp / mm", "Radial shift ΔRp / mm"),
                    min_value=-20.0,
                    max_value=20.0,
                    step=0.01,
                    key="in_radial_shift",
                )
            with st.expander(tr("计算精度", "Sampling Resolution"), expanded=False):
                st.number_input(
                    tr("标准齿廓采样点数", "Standard profile sample count"),
                    min_value=256,
                    max_value=20000,
                    step=256,
                    key="sample_points",
                )
                st.number_input(
                    tr("一般齿廓每齿相位网格", "General profile phase bins per tooth"),
                    min_value=32,
                    max_value=512,
                    step=32,
                    key="general_bins",
                )
            with st.container(horizontal=True):
                st.button(
                    tr("载入有效基准 V", "Load Valid Baseline V"),
                    on_click=_load_valid_baseline,
                    icon=":material/check_circle:",
                )
                st.button(
                    tr("默认诊断 A", "Default Diagnostic A"),
                    on_click=_load_default_diagnostic,
                    icon=":material/science:",
                )

    try:
        computation = build_design_computation(
            st.session_state.parameters,
            st.session_state.modification,
            st.session_state.sample_points,
            st.session_state.general_bins,
        )
    except ValueError as error:
        st.error(tr("当前设计参数无法生成模型：", "The current design parameters cannot generate a model: ") + translate_error(error))
        st.caption(tr("请修改左侧参数后重新计算，或返回上一次有效的设计。", "Modify the parameters on the left and recalculate, or return to the last valid design."))
        render_recovery("workspace_restore_failed")
        return

    with view_column:
        with st.container(border=True):
            toolbar = st.columns([2.2, 1, 1, 1], vertical_alignment="bottom")
            view_mode = toolbar[0].segmented_control(
                tr("模型视图", "Model View"),
                ["三维模型", "二维齿廓"],
                format_func=lambda option: tr(option, {"三维模型": "3D Model", "二维齿廓": "2D Profile"}[option]),
                default="三维模型",
                key="workspace_view",
            )
            show_pins = toolbar[1].toggle(tr("针齿", "Pins"), value=True)
            show_output = toolbar[2].toggle(tr("输出孔", "Output Holes"), value=True)
            toolbar[3].caption(
                tr("可用鼠标旋转、缩放和框选", "Rotate, zoom, and select regions with the mouse")
            )
            if view_mode == "三维模型":
                figure = model_3d_figure(
                    computation,
                    show_pins=show_pins,
                    show_output=show_output,
                )
                st.plotly_chart(
                    figure,
                    width="stretch",
                    alt=tr("可旋转的三维摆线轮、针齿和输出孔模型", "Rotatable 3D model of the cycloid disc, pins, and output holes"),
                )
            else:
                figure = profile_figure(
                    computation,
                    show_pins=show_pins,
                    show_standard=computation.standard_points is not None,
                )
                st.plotly_chart(
                    figure,
                    width="stretch",
                    alt=tr("摆线轮二维工作齿廓", "2D working profile of the cycloid disc"),
                )

        metric_columns = st.columns(5)
        radii = (computation.points**2).sum(axis=1) ** 0.5
        metric_columns[0].metric(
            tr("状态", "Status"),
            tr("可用候选" if computation.is_usable else "需检查", "Usable Candidate" if computation.is_usable else "Needs Review"),
            border=True,
        )
        metric_columns[1].metric(
            tr("最大外径", "Maximum Outer Diameter"),
            f"{2 * float(radii.max()):.3f} mm",
            border=True,
        )
        metric_columns[2].metric(
            tr("最小半径", "Minimum Radius"),
            f"{float(radii.min()):.3f} mm",
            border=True,
        )
        metric_columns[3].metric(
            tr("传动比", "Transmission Ratio"),
            f"{transmission_ratio(computation.parameters):.6g}",
            border=True,
        )
        metric_columns[4].metric(tr("模式", "Mode"), translate_text(computation.mode), border=True)

    if not computation.is_usable:
        st.error(tr("当前几何未通过正则性初检，模型仅用于诊断。", "The current geometry failed the preliminary regularity check. The model is for diagnosis only."))
    for warning in computation.warnings:
        st.warning(translate_text(warning))