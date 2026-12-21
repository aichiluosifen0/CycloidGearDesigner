from dataclasses import replace

import streamlit as st

from core import CycloidParameters, transmission_ratio
from reverse_design import ReverseDesignConstraints, recommend_reverse_parameters
from ui.components import apply_parameters, apply_project
from ui.i18n import join_texts, tr, translate_error, translate_text


VALID_BASELINE = replace(CycloidParameters(), e=1.0)


def _load_baseline():
    apply_parameters(VALID_BASELINE)
    st.session_state.project_name = tr("有效基准组 V", "Valid Baseline V")
    st.session_state.project_notes = tr(
        "e=1.0 mm 的有效几何基准方案。",
        "Valid geometry baseline with e=1.0 mm.",
    )


def _load_original_default():
    apply_parameters(CycloidParameters())
    st.session_state.project_name = tr("原始默认诊断组 A", "Original Default Diagnostic Group A")
    st.session_state.project_notes = tr(
        "e=1.5 mm，仅作为失败诊断用例。",
        "e=1.5 mm; used only as a failed diagnostic case.",
    )


def _load_project(project_id: str):
    project = st.session_state.project_store.load_project(project_id)
    apply_project(project)


def _apply_reverse_candidate(parameters):
    apply_parameters(parameters)
    st.session_state.project_name = tr("反向推荐候选", "Reverse Recommendation Candidate")
    st.session_state.project_notes = tr(
        "由目标传动比和最大外径生成的候选方案。",
        "Candidate generated from the target transmission ratio and maximum outer diameter.",
    )


def render():
    st.header(tr("设计参数", "Design Parameters"))
    st.caption(tr("修改参数后，所有页面使用同一会话状态重新计算。", "After changing parameters, all pages recalculate using the same session state."))
    for message in st.session_state.state_errors:
        st.error(message)

    geometry_tab, transmission_tab, reverse_tab, project_tab = st.tabs(
        [tr("几何参数", "Geometry"), tr("传动与修形", "Transmission & Modification"), tr("反向推荐", "Reverse Recommendation"), tr("方案管理", "Project Management")]
    )
    with geometry_tab:
        columns = st.columns(3)
        with columns[0]:
            st.number_input(tr("针齿数 Zp", "Number of Pin Teeth Zp"), min_value=3, max_value=500, step=1, key="in_Zp")
            st.number_input(tr("摆线轮齿数 Zc", "Number of Cycloid Disc Teeth Zc"), min_value=3, max_value=499, step=1, key="in_Zc")
            st.number_input(tr("针齿分布圆半径 Rp / mm", "Pin Pitch Circle Radius Rp / mm"), min_value=1.0, max_value=5000.0, step=1.0, key="in_Rp")
        with columns[1]:
            st.number_input(tr("针齿半径 rp / mm", "Pin Radius rp / mm"), min_value=0.1, max_value=100.0, step=0.1, key="in_rp")
            st.number_input(tr("偏心距 e / mm", "Eccentricity e / mm"), min_value=0.001, max_value=100.0, step=0.1, key="in_e")
            st.number_input(tr("摆线轮厚度 B / mm", "Cycloid Disc Thickness B / mm"), min_value=0.1, max_value=500.0, step=1.0, key="in_B")
        with columns[2]:
            parameters = st.session_state.parameters
            st.metric(tr("齿数差 Δ", "Tooth Count Difference Δ"), parameters.delta)
            st.metric(tr("传动比 i = n1/n2", "Transmission Ratio i = n1/n2"), f"{transmission_ratio(parameters):.6g}")
            if parameters.delta == 1:
                st.info(tr("使用 Δ=1 标准解析包络。", "Using the standard analytical envelope for Δ=1."))
            else:
                st.warning(tr("使用一般齿数差实验性内包络重建。", "Using experimental inner-envelope reconstruction for a general tooth count difference."))
            baseline_column, default_column = st.columns(2)
            baseline_column.button(
                tr("载入有效基准 V", "Load Valid Baseline V"),
                on_click=_load_baseline,
                width="stretch",
            )
            default_column.button(
                tr("原始默认诊断 A", "Original Default Diagnostics A"),
                on_click=_load_original_default,
                width="stretch",
            )

    with transmission_tab:
        columns = st.columns(3)
        with columns[0]:
            st.number_input(tr("输入转速 n1 / rpm", "Input Speed n1 / rpm"), step=100.0, key="in_speed")
        with columns[1]:
            st.number_input(tr("输入角 θ / degree", "Input Angle θ / degree"), min_value=-360.0, max_value=360.0, step=1.0, key="in_angle")
        with columns[2]:
            st.number_input(tr("额定输出转矩 T / N·m", "Rated Output Torque T / N·m"), min_value=0.0, step=10.0, key="in_torque")
        st.caption(tr("额定转矩当前仅记录，不用于声称接触强度或寿命合格。", "Rated torque is currently recorded only; it is not used to claim adequate contact strength or service life."))

        st.subheader(tr("摆线轮修形", "Cycloid Disc Modification"))
        columns = st.columns(2)
        with columns[0]:
            st.number_input(
                tr("等距修形量 δn / mm", "Equidistant Modification Amount δn / mm"),
                min_value=-20.0,
                max_value=20.0,
                step=0.01,
                key="in_normal_offset",
                help=tr("正值沿外法线增加材料，负值去除材料。", "Positive values add material along the outer normal; negative values remove material."),
            )
        with columns[1]:
            st.number_input(
                tr("径向移距 ΔRp / mm", "Radial Displacement ΔRp / mm"),
                min_value=-20.0,
                max_value=20.0,
                step=0.01,
                key="in_radial_shift",
                help=tr("改变等效针齿分布圆半径，不做坐标缩放。", "Changes the equivalent pin pitch circle radius without scaling coordinates."),
            )

        st.subheader(tr("计算精度", "Calculation Accuracy"))
        columns = st.columns(2)
        with columns[0]:
            st.number_input(
                tr("标准齿廓采样点数", "Standard Profile Sampling Points"),
                min_value=256,
                max_value=20000,
                step=256,
                key="sample_points",
            )
        with columns[1]:
            st.number_input(
                tr("一般齿廓每齿相位网格", "General Profile Phase Grid per Tooth"),
                min_value=32,
                max_value=512,
                step=32,
                key="general_bins",
            )

    with reverse_tab:
        st.caption(
            tr("根据目标传动比和最大外径生成候选。该问题欠约束，结果不是唯一解；额定转矩不参与推荐，也不代表强度合格。", "Generate candidates from the target transmission ratio and maximum outer diameter. This underconstrained problem has no unique solution; rated torque does not participate in the recommendation and does not indicate adequate strength.")
        )
        reverse_columns = st.columns(3)
        target_ratio_abs = reverse_columns[0].number_input(
            tr("目标传动比绝对值", "Target Absolute Transmission Ratio"),
            min_value=1.0,
            max_value=1000.0,
            value=39.0,
            step=1.0,
        )
        max_outer_diameter = reverse_columns[1].number_input(
            tr("最大外径 / mm", "Maximum Outer Diameter / mm"),
            min_value=20.0,
            max_value=5000.0,
            value=120.0,
            step=5.0,
        )
        target_K1 = reverse_columns[2].number_input(
            tr("目标 K1", "Target K1"),
            min_value=0.1,
            max_value=0.99,
            value=0.8,
            step=0.05,
        )
        reverse_columns = st.columns(3)
        pin_radius_ratio = reverse_columns[0].number_input(
            tr("针半径比 rp/Rp", "Pin Radius Ratio rp/Rp"),
            min_value=0.01,
            max_value=0.2,
            value=0.04,
            step=0.01,
        )
        max_pin_count = reverse_columns[1].number_input(
            tr("最大针齿数", "Maximum Number of Pin Teeth"),
            min_value=10,
            max_value=300,
            value=120,
            step=10,
        )
        tooth_differences = reverse_columns[2].multiselect(
            tr("允许齿数差", "Allowed Tooth Count Differences"),
            [1, 2, 3, 4],
            default=[1, 2, 3],
        )
        if st.button(tr("生成候选", "Generate Candidates"), type="primary"):
            try:
                constraints = ReverseDesignConstraints(
                    target_ratio_abs=float(target_ratio_abs),
                    max_outer_diameter=float(max_outer_diameter),
                    target_K1=float(target_K1),
                    pin_radius_ratio=float(pin_radius_ratio),
                    tooth_differences=tuple(tooth_differences),
                    max_pin_count=int(max_pin_count),
                )
                with st.spinner(tr("正在生成并初检候选…", "Generating candidates and performing initial checks…")):
                    result = recommend_reverse_parameters(constraints)
                st.session_state.reverse_result = result
            except Exception as error:
                st.error(tr("候选生成失败：", "Candidate generation failed: ") + translate_error(error))

        reverse_result = st.session_state.get("reverse_result")
        if reverse_result is not None:
            for warning in reverse_result.warnings:
                st.warning(translate_text(warning))
            rows = [
                {
                    tr("候选", "Candidate"): candidate.label,
                    tr("Zp", "Zp"): candidate.parameters.Zp,
                    tr("Zc", "Zc"): candidate.parameters.Zc,
                    tr("传动比", "Transmission Ratio"): candidate.ratio,
                    tr("K1", "K1"): candidate.parameters.short_amplitude_ratio,
                    tr("实际外径/mm", "Actual Outer Diameter/mm"): candidate.actual_outer_diameter,
                    tr("最小半径/mm", "Minimum Radius/mm"): candidate.minimum_radius,
                    tr("比例精确", "Exact Ratio"): candidate.is_ratio_exact,
                    tr("正则", "Regular"): candidate.is_regular,
                    tr("自交", "Self-intersections"): candidate.self_intersection_count,
                    tr("可用", "Usable"): candidate.is_usable,
                    tr("说明", "Notes"): join_texts(candidate.warnings),
                }
                for candidate in reverse_result.candidates
            ]
            if rows:
                st.dataframe(rows, width="stretch")
                candidates = {
                    candidate.label: candidate
                    for candidate in reverse_result.candidates
                }
                selected_label = st.selectbox(tr("反向候选", "Reverse Candidate"), list(candidates))
                st.button(
                    tr("应用选中的反向候选", "Apply Selected Reverse Candidate"),
                    on_click=_apply_reverse_candidate,
                    args=(candidates[selected_label].parameters,),
                )
            else:
                st.info(tr("没有满足当前约束的候选。", "No candidates satisfy the current constraints."))

    with project_tab:
        st.text_input(tr("方案名称", "Project Name"), key="project_name")
        st.text_area(tr("方案说明", "Project Notes"), key="project_notes", height=80)
        if st.button(tr("保存当前方案", "Save Current Project"), type="primary"):
            try:
                project = st.session_state.project_store.create_project(
                    name=st.session_state.project_name,
                    parameters=st.session_state.parameters,
                    transmission=st.session_state.transmission,
                    modification=st.session_state.modification,
                    output=st.session_state.output,
                    notes=st.session_state.project_notes,
                )
            except Exception as error:
                st.error(tr("保存失败：", "Failed to save project: ") + translate_error(error))
            else:
                st.success(f"{tr('已保存方案', 'Saved project')} {project.name}")

        summaries = st.session_state.project_store.list_projects()
        if summaries:
            options = {
                f"{summary.name} | Zp={summary.Zp}, Zc={summary.Zc}, e={summary.e:g}": summary
                for summary in summaries
            }
            selected_label = st.selectbox(tr("历史方案", "Saved Projects"), list(options))
            selected = options[selected_label]
            load_column, copy_column, delete_column = st.columns(3)
            load_column.button(
                tr("读取", "Load"),
                on_click=_load_project,
                args=(selected.project_id,),
                width="stretch",
            )
            if copy_column.button(tr("复制", "Duplicate"), width="stretch"):
                try:
                    duplicate = st.session_state.project_store.copy_project(
                        selected.project_id
                    )
                except Exception as error:
                    st.error(tr("复制失败：", "Failed to duplicate project: ") + translate_error(error))
                else:
                    st.success(f"{tr('已复制为', 'Duplicated as')} {duplicate.name}")
            if delete_column.button(tr("删除", "Delete"), width="stretch"):
                try:
                    st.session_state.project_store.delete_project(
                        selected.project_id
                    )
                except Exception as error:
                    st.error(tr("删除失败：", "Failed to delete project: ") + translate_error(error))
                else:
                    st.success(tr("已删除方案", "Project deleted"))
        else:
            st.caption(tr("当前没有保存的方案。", "No saved projects yet."))