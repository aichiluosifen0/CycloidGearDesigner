from dataclasses import replace

import streamlit as st

from core import CycloidParameters, output_speed_rpm, transmission_ratio
from ui.components import (
    apply_parameters,
    build_design_computation,
    motion_animation_figure,
    motion_comparison_animation_figure,
)
from ui.i18n import tr, translate_text


def _load_valid_baseline():
    apply_parameters(replace(CycloidParameters(), e=1.0))


def render():
    st.header(tr("啮合运动", "Meshing Motion"))
    computation = build_design_computation(
        st.session_state.parameters,
        st.session_state.modification,
        st.session_state.sample_points,
        st.session_state.general_bins,
    )
    parameters = st.session_state.parameters
    columns = st.columns(5)
    columns[0].metric(tr("传动比", "Transmission ratio"), f"{transmission_ratio(parameters):.6g}")
    columns[1].metric(
        tr("输出转速", "Output speed"),
        f"{output_speed_rpm(st.session_state.transmission.input_speed_rpm, parameters):.6f} rpm",
    )
    columns[2].metric(
        tr("输入轴转速", "Input speed"),
        f"{st.session_state.transmission.input_speed_rpm:g} rpm",
    )
    columns[3].metric(tr("摆线轮齿数", "Disc teeth"), parameters.Zc)
    columns[4].metric(
        tr("几何状态", "Geometry status"),
        tr("可用候选", "Usable candidate") if computation.is_usable else tr("需检查", "Check required"),
        border=True,
    )

    view_mode = st.segmented_control(
        tr("模型视图", "Model view"),
        ["二维 + 三维对照", "二维运动"],
        default="二维 + 三维对照",
        format_func=lambda value: tr(value, "2D + 3D comparison" if value == "二维 + 三维对照" else "2D motion"),
        key="motion_view",
    )
    controls = st.columns(4)
    show_output = controls[0].checkbox(
        tr("显示输出销孔", "Show output pins / holes"), value=True, key="motion_show_output"
    )
    show_contacts = controls[1].checkbox(
        tr("显示啮合切点", "Show contact points"), value=True, key="motion_show_contacts"
    )
    show_orbit = controls[2].checkbox(
        tr("显示盘心轨迹", "Show center orbit"), value=True, key="motion_show_orbit"
    )
    controls[3].number_input(
        tr("播放速度 / deg·s⁻¹", "Playback speed / deg·s⁻¹"),
        min_value=5.0,
        max_value=360.0,
        step=5.0,
        key="motion_speed_deg_s",
    )

    if not computation.is_usable:
        short_amplitude_ratio = (
            computation.regularity.short_amplitude_ratio
            if computation.regularity is not None
            else float("nan")
        )
        st.warning(
            tr(
                "当前是未通过正则性检查的诊断几何，锯状或自交齿廓不是正常摆线轮形状。",
                "This diagnostic geometry failed the regularity check; serrated or self-intersecting profiles are not valid discs.",
            )
            + f" K1={short_amplitude_ratio:.3f} (K1<1). "
            + tr(
                "默认 A 组 e=1.5 mm 就是此类算例，可切换到有效基准 V。",
                "The default group A (e=1.5 mm) is such a case; switch to valid baseline V.",
            )
        )
        st.button(
            tr("载入有效基准 V（e=1.0 mm）", "Load valid baseline V (e=1.0 mm)"),
            on_click=_load_valid_baseline,
            key="motion_load_baseline",
            icon=":material/check_circle:",
        )

    if view_mode == "二维 + 三维对照":
        figure = motion_comparison_animation_figure(
            computation,
            show_output=show_output,
            show_contacts=show_contacts,
            show_orbit=show_orbit,
            speed_deg_s=st.session_state.motion_speed_deg_s,
        )
        st.plotly_chart(
            figure,
            width="stretch",
            alt=tr(
                "同步播放同一输入角的二维啮合数学模型与三维摆线轮实体对照",
                "Synchronized playback of the 2D mathematical and 3D solid views at the same input angle",
            ),
            key="motion_chart",
        )
    else:
        figure = motion_animation_figure(
            computation,
            show_output=show_output,
            show_contacts=show_contacts,
            show_orbit=show_orbit,
            speed_deg_s=st.session_state.motion_speed_deg_s,
        )
        st.plotly_chart(
            figure,
            width="stretch",
            alt=tr("摆线轮偏心公转与低速自转的啮合运动动画", "Meshing animation of disc orbit and low-speed rotation"),
            key="motion_chart",
        )
    st.caption(
        tr(
            "对照视图使用同一个输入角：左侧为固定坐标系下的二维啮合数学模型，右侧为带输出孔的三维实体。点击图表上方的“播放/暂停”可连续播放，拖动图表下方滑块可定位输入角，二维与三维始终同步。左侧默认隐藏输出销孔，避免遮挡啮合关系；切换到“二维运动”可使用单独的二维动画。",
            "Both views use the same input angle: a fixed-frame 2D mathematical model on the left and a 3D solid with output holes on the right. Use Play/Pause above the chart for continuous playback, or drag the slider below it to set the input angle; 2D and 3D stay synchronized. Output pins are hidden on the left to keep meshing visible; switch to 2D motion for the standalone 2D animation.",
        )
        + " "
        + tr(
            "对照视图由浏览器本地播放，不依赖页面定时刷新；播放速度可在播放前调整，暂停后可拖动输入角。",
            "Comparison playback runs locally in the browser and does not depend on timed page refreshes. Set the playback speed before playing, then drag the input angle while paused.",
        )
        + " "
        + tr(
            "啮合切点按修形后的等效针齿计算，只表示几何共轭位置，不代表载荷接触；一般齿数差（Δ>1）模式没有解析包络，不显示切点。",
            "Contact points use modified equivalent pins and indicate geometric conjugacy only, not loaded contact. General tooth-difference modes (Δ>1) have no analytical envelope and do not show contact points.",
        )
        + " "
        + tr(
            "动画按输入轴一整圈循环，摆线轮每圈只自转 ψ=-Δ/Zc·360°，所以循环衔接处姿态会跳变。齿廓显示使用约 800 个点，几何验证仍使用完整采样。",
            "Playback loops once per input revolution while the disc rotates only ψ=-Δ/Zc·360°, so its pose jumps at the loop boundary. About 800 points are displayed; geometric validation still uses the full sample.",
        )
    )
    if not computation.is_usable:
        st.error(tr("几何正则性未通过，运动图仅用于诊断，不能据此宣称无干涉。", "Geometry regularity failed; motion plots are diagnostic only and do not demonstrate clearance."))

    if parameters.delta == 1:
        st.subheader(tr("快速全周期检查", "Quick Full-Cycle Check"))
        if st.button(tr("运行全周期针齿间隙检查", "Run full-cycle pin clearance check")):
            from verification import check_pin_interference

            with st.spinner(tr("正在计算…", "Computing…")):
                result = check_pin_interference(
                    parameters,
                    computation.points,
                    pose_count=73,
                    contact_tolerance=5e-3,
                    profile_chord_error=computation.profile_chord_error,
                )
            st.write(
                {
                    tr("分类", "classification"): translate_text(result.classification),
                    tr("最小间隙 / mm", "min_gap_mm"): result.min_gap,
                    tr("最大间隙 / mm", "max_gap_mm"): result.max_gap,
                    tr("干涉接触数", "detected_interference_contacts"): result.total_interference_contacts,
                    tr("检测分辨率 / mm", "detection_resolution_mm"): result.detection_resolution,
                }
            )
    else:
        st.info(tr("一般齿数差模式的动画为实验性候选几何，请到验证页面运行专项检查。", "General tooth-difference animations use experimental candidate geometry; run dedicated checks on the verification page."))
