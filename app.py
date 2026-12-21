from pathlib import Path

import streamlit as st

from core import output_speed_rpm, transmission_ratio
from storage.project_store import set_language
from ui.components import init_app_state, persist_all_state, render_recovery
from ui.i18n import tr, translate_error
from ui.page_design import render as render_design
from ui.page_export import render as render_export
from ui.page_motion import render as render_motion
from ui.page_output import render as render_output
from ui.page_profile import render as render_profile
from ui.page_verification import render as render_verification
from ui.page_workspace import render as render_workspace

VERSION = (Path(__file__).resolve().parent / "VERSION").read_text(
    encoding="utf-8"
).strip()


st.set_page_config(
    page_title="CycloidGear Designer",
    layout="wide",
    initial_sidebar_state="expanded",
)


init_app_state()
persist_all_state()
set_language(st.session_state.language)

PAGES = {
    "工作台": render_workspace,
    "设计参数": render_design,
    "二维齿廓": render_profile,
    "啮合运动": render_motion,
    "数学验证": render_verification,
    "输出销孔": render_output,
    "导出": render_export,
}
PAGE_LABELS = {
    "工作台": ("工作台", "Workspace"),
    "设计参数": ("设计参数", "Design Parameters"),
    "二维齿廓": ("二维齿廓", "2D Profile"),
    "啮合运动": ("啮合运动", "Meshing Motion"),
    "数学验证": ("数学验证", "Verification"),
    "输出销孔": ("输出销孔", "Output Pins"),
    "导出": ("导出", "Export"),
}


st.sidebar.title("CycloidGear Designer")
st.sidebar.caption(
    tr(
        f"v{VERSION} · RV 减速器摆线轮设计与验证",
        f"v{VERSION} · RV Reducer Cycloidal Disc Design & Verification",
    )
)
st.sidebar.selectbox(
    "语言 / Language",
    ["中文", "English"],
    key="language",
    help=tr("选择软件界面语言", "Choose the interface language"),
)
page_name = st.sidebar.radio(
    tr("页面", "Page"),
    list(PAGES),
    format_func=lambda value: tr(*PAGE_LABELS[value]),
    key="active_page",
)
st.sidebar.divider()

parameters = st.session_state.parameters
st.sidebar.metric(tr("传动比 i", "Ratio i"), f"{transmission_ratio(parameters):.6g}")
st.sidebar.caption(
    f"Zp={parameters.Zp}, Zc={parameters.Zc}, e={parameters.e:g} mm"
)
st.sidebar.caption(
    tr("输出转速 ", "Output speed ")
    + f"{output_speed_rpm(st.session_state.transmission.input_speed_rpm, parameters):.6f} rpm"
)
st.sidebar.caption(
    tr("Δ=1 标准包络", "Δ=1 analytical envelope")
    if parameters.delta == 1
    else tr(f"Δ={parameters.delta} 一般齿廓（实验）", f"Δ={parameters.delta} general profile (experimental)")
)
if st.session_state.state_errors:
    st.sidebar.error(tr("当前输入存在错误，页面仍使用上一次有效参数。", "Invalid input; pages still use the last valid parameters."))
    for error in st.session_state.state_errors:
        st.sidebar.caption(error)
    if page_name != "工作台":
        render_recovery("sidebar_restore")

try:
    PAGES[page_name]()
except Exception as error:
    st.error(tr("当前参数或计算无法完成：", "The current parameters or calculation could not be completed: ") + translate_error(error))
    st.caption(tr("请修改设计参数后重新计算，或返回上一次有效的设计。", "Modify the design parameters and recalculate, or restore the last valid design."))
    render_recovery("global_restore")
    with st.expander(tr("技术详情", "Technical details")):
        st.exception(error)

st.sidebar.divider()
st.sidebar.caption(
    tr(
        "提示：默认 A 组 e=1.5 mm 是失败诊断用例；可载入有效基准 V（e=1.0 mm）进行正常设计研究。",
        "Tip: the default group A (e=1.5 mm) is a failed diagnostic case. Load valid baseline V (e=1.0 mm) for normal design studies.",
    )
)
