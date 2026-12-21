import numpy as np
import plotly.graph_objects as go
import streamlit as st

from core import output_radial_clearance
from ui.components import build_design_computation, motion_figure
from ui.i18n import tr
from verification import validate_output_pin_motion


def render():
    st.header(tr("输出销孔", "Output Pin Holes"))
    st.caption(tr("本页只做运动学校核，不包含销孔接触强度、轴承寿命或公差设计。", "This page performs kinematic checks only; it does not cover pin-hole contact strength, bearing life, or tolerance design."))
    columns = st.columns(3)
    with columns[0]:
        st.number_input(tr("输出销数量", "Output Pin Count"), min_value=1, max_value=100, step=1, key="in_output_count")
        st.number_input(tr("分布圆半径 Ro / mm", "Pitch Circle Radius Ro / mm"), min_value=1.0, step=1.0, key="in_output_radius")
        st.number_input(tr("输出销半径 / mm", "Output Pin Radius / mm"), min_value=0.1, step=0.1, key="in_output_pin_radius")
    with columns[1]:
        st.checkbox(tr("不使用滚子", "No Roller"), key="in_output_no_roller")
        st.number_input(
            tr("滚子半径 / mm", "Roller Radius / mm"),
            min_value=0.1,
            step=0.1,
            key="in_output_roller_radius",
            disabled=st.session_state.in_output_no_roller,
        )
        st.number_input(tr("输出孔半径 / mm", "Output Hole Radius / mm"), min_value=0.1, step=0.1, key="in_output_hole_radius")
    with columns[2]:
        st.number_input(tr("首个输出销相位 / degree", "First Output Pin Phase / degree"), step=1.0, key="in_output_phase_deg")
        output = st.session_state.output
        st.metric(tr("有效输出销半径", "Effective Output Pin Radius"), f"{output.effective_radius:.3f} mm")
        clearance = output_radial_clearance(st.session_state.parameters, output)
        st.metric(tr("理想径向间隙", "Ideal Radial Clearance"), f"{clearance:.4f} mm")
        if clearance < 0:
            st.error(tr("输出销孔几何干涉。", "Output pin-hole geometry interference."))

    parameters = st.session_state.parameters
    validation = validate_output_pin_motion(parameters, output)
    result_columns = st.columns(4)
    result_columns[0].metric(tr("最小中心距", "Minimum Center Distance"), f"{validation.minimum_center_distance:.6f} mm")
    result_columns[1].metric(tr("最大中心距", "Maximum Center Distance"), f"{validation.maximum_center_distance:.6f} mm")
    result_columns[2].metric(tr("最小表面间隙", "Minimum Surface Clearance"), f"{validation.minimum_surface_clearance:.6f} mm")
    result_columns[3].metric(
        tr("运动状态", "Motion Status"),
        tr("通过", "Pass") if validation.is_clear else tr("干涉", "Interference"),
    )

    computation = build_design_computation(
        parameters,
        st.session_state.modification,
        st.session_state.sample_points,
        st.session_state.general_bins,
    )
    angle = st.slider(
        tr("检查输入角 / degree", "Inspection Input Angle / degree"),
        min_value=0.0,
        max_value=360.0,
        value=0.0,
        step=1.0,
        key="output_motion_angle",
    )
    st.plotly_chart(
        motion_figure(computation, angle, show_output=True),
        width="stretch",
    )

    st.subheader(tr("孔径敏感性", "Hole Radius Sensitivity"))
    minimum_hole_radius = output.effective_radius + parameters.e
    hole_radii = np.linspace(minimum_hole_radius, minimum_hole_radius + 0.6, 13)
    clearances = hole_radii - output.effective_radius - parameters.e
    figure = go.Figure(
        go.Scatter(
            x=hole_radii,
            y=clearances,
            mode="lines+markers",
            name=tr("理想径向间隙", "Ideal Radial Clearance"),
        )
    )
    figure.add_hline(y=0.0, line_dash="dash", line_color="#D55E00")
    figure.update_layout(
        template="plotly_white",
        xaxis_title=tr("输出孔半径 / mm", "Output Hole Radius / mm"),
        yaxis_title=tr("径向间隙 / mm", "Radial Clearance / mm"),
        height=320,
    )
    st.plotly_chart(figure, width="stretch")
    st.caption(tr(
        "间隙公式 c_o = rh - reff - e 仅在理想同阵列、同相位输出机构下成立。",
        "The clearance formula c_o = rh - reff - e applies only to an ideal output mechanism with identical arrays and phases.",
    ))