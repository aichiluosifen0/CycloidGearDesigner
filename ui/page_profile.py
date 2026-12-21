import streamlit as st

from ui.components import build_design_computation, profile_figure
from ui.i18n import tr, translate_text


def render():
    st.header(tr("二维齿廓", "2D Tooth Profile"))
    computation = build_design_computation(
        st.session_state.parameters,
        st.session_state.modification,
        st.session_state.sample_points,
        st.session_state.general_bins,
    )
    if not computation.is_usable:
        st.error(tr(
            "当前参数未通过几何正则性初检，结果仅用于诊断，不能视为有效设计。",
            "The current parameters failed the preliminary geometry regularity check. Results are for diagnosis only and must not be treated as a valid design.",
        ))
    for warning in computation.warnings:
        st.warning(translate_text(warning))

    columns = st.columns(5)
    radii = (computation.points**2).sum(axis=1) ** 0.5
    columns[0].metric(tr("模式", "Mode"), translate_text(computation.mode))
    columns[1].metric(tr("最大外径", "Maximum Outside Diameter"), f"{2 * float(radii.max()):.3f} mm")
    columns[2].metric(tr("最小半径", "Minimum Radius"), f"{float(radii.min()):.3f} mm")
    columns[3].metric(tr("采样点", "Sample Points"), len(computation.points))
    effective = computation.effective_parameters
    columns[4].metric(tr("K1", "K1"), f"{effective.short_amplitude_ratio:.4f}")

    controls = st.columns(3)
    show_pins = controls[0].checkbox(tr("显示针齿和辅助圆", "Show Pins and Auxiliary Circles"), value=True)
    show_standard = controls[1].checkbox(
        tr("显示修形前齿廓", "Show Profile Before Modification"),
        value=computation.standard_points is not None,
        disabled=computation.standard_points is None,
    )
    controls[2].caption(tr("使用图形右上角工具栏可保存 PNG。", "Use the toolbar in the upper-right corner of the plot to save a PNG."))

    figure = profile_figure(
        computation,
        show_pins=show_pins,
        show_standard=show_standard,
    )
    st.plotly_chart(figure, width="stretch")

    if computation.regularity is not None:
        regularity = computation.regularity
        st.subheader(tr("曲率与偏置正则性", "Curvature and Offset Regularity"))
        data_columns = st.columns(4)
        data_columns[0].metric(tr("S 最小值", "Minimum S"), f"{regularity.S_min:.5f} mm")
        data_columns[1].metric(tr("h 最小值", "Minimum h"), f"{regularity.h_min:.5f}")
        data_columns[2].metric(tr("h 最大值", "Maximum h"), f"{regularity.h_max:.5f}")
        data_columns[3].metric(tr("h 符号变化", "h Sign Changes"), regularity.h_sign_changes)
    else:
        general = computation.general
        st.subheader(tr("一般齿数差重建", "General Tooth-Count-Difference Reconstruction"))
        if general is not None:
            detail_columns = st.columns(4)
            detail_columns[0].metric(tr("分支数", "Branch Count"), len(general.branches))
            detail_columns[1].metric(tr("采样密度", "Sampling Density"), general.samples_per_bin)
            detail_columns[2].metric(tr("角分辨率", "Angular Resolution"), f"{general.angular_resolution:.3e} rad")
            detail_columns[3].metric(
                tr("密度收敛", "Density Convergence"),
                tr("是", "Yes") if general.sampling_converged else tr("否", "No"),
            )