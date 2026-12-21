import json
import re
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

from export import export_coordinates_csv, export_profile_csv, export_profile_dxf
from storage import DesignProject, project_to_dict
from ui.components import build_design_computation, profile_figure
from ui.i18n import tr, translate_text, translate_texts


def _safe_name(name):
    cleaned = re.sub(r'[<>:"/\\|?*]+', "_", name).strip(" .")
    return cleaned or "cycloid_design"


def _file_bytes(path):
    return Path(path).read_bytes()


def render():
    st.header(tr("导出", "Export"))
    computation = build_design_computation(
        st.session_state.parameters,
        st.session_state.modification,
        st.session_state.sample_points,
        st.session_state.general_bins,
    )
    if not computation.is_usable:
        st.warning(tr(
            "当前几何未通过正则性初检，导出文件仅代表当前计算结果，不代表有效设计。",
            "The current geometry failed the preliminary regularity check. Exported files represent only the current calculation and do not constitute a valid design.",
        ))
    base_name = _safe_name(st.session_state.project_name)
    now = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    project = DesignProject(
        project_id=uuid.uuid4().hex,
        name=st.session_state.project_name,
        created_utc=now,
        updated_utc=now,
        parameters=st.session_state.parameters,
        transmission=st.session_state.transmission,
        modification=st.session_state.modification,
        output=st.session_state.output,
        notes=st.session_state.project_notes,
    )
    json_bytes = json.dumps(
        project_to_dict(project),
        ensure_ascii=False,
        indent=2,
    ).encode("utf-8")

    with tempfile.TemporaryDirectory() as directory:
        directory = Path(directory)
        if computation.sample is not None:
            csv_result = export_profile_csv(
                directory / "profile.csv",
                computation.sample,
            )
        else:
            csv_result = export_coordinates_csv(
                directory / "profile.csv",
                computation.points,
                coordinate_system="disc",
                metadata={"mode": computation.mode},
            )
        dxf_result = export_profile_dxf(
            directory / "profile.dxf",
            computation.points,
        )
        csv_bytes = _file_bytes(csv_result.path)
        dxf_bytes = _file_bytes(dxf_result.path)

    html_bytes = profile_figure(computation).to_html(
        include_plotlyjs="inline",
        full_html=True,
        config={"displaylogo": False},
    ).encode("utf-8")

    st.subheader(tr("当前结果指纹", "Current Result Fingerprint"))
    st.write(
        {
            tr("模式", "Mode"): translate_text(computation.mode),
            tr("采样点数", "Point Count"): len(computation.points),
            tr("可用", "Usable"): computation.is_usable,
            tr("齿廓弦误差 / mm", "Profile Chord Error / mm"): computation.profile_chord_error,
            tr("警告", "Warnings"): translate_texts(computation.warnings),
        }
    )

    columns = st.columns(2)
    columns[0].download_button(
        tr("下载 JSON 方案", "Download JSON Project"),
        data=json_bytes,
        file_name=f"{base_name}.json",
        mime="application/json",
        width="stretch",
    )
    columns[0].download_button(
        tr("下载 CSV 坐标", "Download CSV Coordinates"),
        data=csv_bytes,
        file_name=f"{base_name}.csv",
        mime="text/csv",
        width="stretch",
    )
    columns[1].download_button(
        tr("下载 DXF 齿廓", "Download DXF Profile"),
        data=dxf_bytes,
        file_name=f"{base_name}.dxf",
        mime="application/dxf",
        width="stretch",
    )
    columns[1].download_button(
        tr("下载交互 HTML 图", "Download Interactive HTML Plot"),
        data=html_bytes,
        file_name=f"{base_name}.html",
        mime="text/html",
        width="stretch",
    )
    st.info(tr(
        "PNG 可由 Plotly 图右上角工具栏保存；PDF 计算报告尚未实现。"
        "DXF 已在生成本次下载内容时执行单位、闭合和坐标回读校验。",
        "PNG files can be saved from the toolbar in the upper-right corner of the Plotly plot; PDF calculation reports are not yet implemented. "
        "DXF unit, closure, and coordinate read-back checks were performed while generating this download.",
    ))