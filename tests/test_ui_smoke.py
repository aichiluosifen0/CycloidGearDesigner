import json
from pathlib import Path

from streamlit.testing.v1 import AppTest


APP_PATH = Path(__file__).resolve().parents[1] / "app.py"

MOTION_DYNAMIC_NAMES = {
    "摆线轮",
    "啮合切点",
    "偏心矢量",
    "自转基准线",
    "盘心",
    "输出孔",
    "输出销/滚子",
    "三维摆线轮",
    "三维输出销",
    "三维齿廓边线",
}


def test_streamlit_displays_project_version():
    app = AppTest.from_file(str(APP_PATH), default_timeout=180).run()
    version = (APP_PATH.parent / "VERSION").read_text(encoding="utf-8").strip()
    assert not app.exception
    assert any(
        f"v{version}" in caption.value for caption in app.sidebar.caption
    )


def test_streamlit_pages_load_and_parameter_edit_updates_state():
    app = AppTest.from_file(str(APP_PATH), default_timeout=180).run()
    assert not app.exception
    assert app.radio(key="active_page").value == "工作台"

    app.number_input(key="in_e").set_value(1.0).run()
    assert app.session_state["parameters"].e == 1.0
    assert not app.exception

    for index in range(7):
        app.radio(key="active_page").set_value(
            app.radio(key="active_page").options[index]
        ).run()
        assert not app.exception, f"page index {index} raised"


def test_streamlit_workspace_switches_between_3d_and_2d():
    app = AppTest.from_file(str(APP_PATH), default_timeout=180).run()
    assert not app.exception
    assert app.radio(key="active_page").value == "工作台"
    assert len(app.get("plotly_chart")) == 1
    app.segmented_control(key="workspace_view").set_value("二维齿廓").run()
    assert not app.exception
    assert len(app.get("plotly_chart")) == 1
    assert app.segmented_control(key="workspace_view").value == "二维齿廓"


def test_streamlit_motion_page_sends_client_side_animation_frames():
    app = AppTest.from_file(str(APP_PATH), default_timeout=180).run()
    app.number_input(key="in_e").set_value(1.0).run()
    app.radio(key="active_page").set_value(
        app.radio(key="active_page").options[3]
    ).run()
    assert not app.exception
    assert not any(button.label == "播放" for button in app.button)
    assert app.session_state["motion_speed_deg_s"] == 60.0
    app.segmented_control(key="motion_view").set_value("二维运动").run()
    assert not app.exception
    chart = app.get("plotly_chart")[0]
    assert '"frames"' in chart.proto.spec
    assert '"updatemenus"' in chart.proto.spec
    app.number_input(key="motion_speed_deg_s").set_value(120.0).run()
    assert not app.exception
    assert app.session_state["motion_speed_deg_s"] == 120.0


def test_streamlit_motion_frames_update_only_dynamic_traces():
    app = AppTest.from_file(str(APP_PATH), default_timeout=180).run()
    app.number_input(key="in_e").set_value(1.0).run()
    app.radio(key="active_page").set_value(
        app.radio(key="active_page").options[3]
    ).run()
    assert not app.exception
    app.segmented_control(key="motion_view").set_value("二维运动").run()
    assert not app.exception
    spec = json.loads(app.get("plotly_chart")[0].proto.spec)
    names = [trace.get("name") for trace in spec["data"]]
    assert "固定针齿" in names
    dynamic = {
        index for index, name in enumerate(names) if name in MOTION_DYNAMIC_NAMES
    }
    assert dynamic
    frames = spec["frames"]
    assert frames
    for frame in frames:
        assert set(frame["traces"]) == dynamic
        assert len(frame["data"]) == len(frame["traces"])


def test_streamlit_motion_comparison_plays_2d_and_3d_frames_together():
    app = AppTest.from_file(str(APP_PATH), default_timeout=180).run()
    app.number_input(key="in_e").set_value(1.0).run()
    app.radio(key="active_page").set_value(
        app.radio(key="active_page").options[3]
    ).run()
    assert not app.exception
    assert app.segmented_control(key="motion_view").value == "二维 + 三维对照"
    spec = json.loads(app.get("plotly_chart")[0].proto.spec)
    names = [trace.get("name") for trace in spec["data"]]
    assert "三维固定针齿" in names
    assert "三维摆线轮" in names
    assert "三维输出销" in names
    dynamic = {
        index for index, name in enumerate(names) if name in MOTION_DYNAMIC_NAMES
    }
    assert {names[index] for index in dynamic} >= {
        "摆线轮",
        "三维摆线轮",
        "三维输出销",
        "三维齿廓边线",
    }
    assert spec["layout"]["updatemenus"][0]["buttons"][0]["label"] == "播放"
    assert spec["layout"]["updatemenus"][0]["buttons"][1]["label"] == "暂停"
    frames = spec["frames"]
    assert len(frames) == 72
    assert len(spec["layout"]["sliders"][0]["steps"]) == len(frames)
    for frame in frames:
        assert set(frame["traces"]) == dynamic
        assert len(frame["data"]) == len(frame["traces"])
        types = {trace["type"] for trace in frame["data"]}
        assert {"scatter", "mesh3d", "scatter3d"} <= types
    first, last = frames[0], frames[-1]
    first_profile = first["data"][frame["traces"].index(names.index("摆线轮"))]
    last_profile = last["data"][frame["traces"].index(names.index("摆线轮"))]
    first_disc = first["data"][frame["traces"].index(names.index("三维摆线轮"))]
    last_disc = last["data"][frame["traces"].index(names.index("三维摆线轮"))]
    assert first_profile["x"] != last_profile["x"]
    assert first_disc["x"] != last_disc["x"]


def test_streamlit_language_switch_translates_all_pages():
    app = AppTest.from_file(str(APP_PATH), default_timeout=180).run()
    app.selectbox(key="language").set_value("English").run()
    assert not app.exception
    assert any(subheader.value == "Design Parameters" for subheader in app.subheader)
    assert app.selectbox(key="language").value == "English"
    for index in range(7):
        app.radio(key="active_page").set_value(
            app.radio(key="active_page").options[index]
        ).run()
        assert not app.exception, f"English page index {index} raised"
        if index == 3:
            spec = json.loads(app.get("plotly_chart")[0].proto.spec)
            labels = [
                button["label"]
                for button in spec["layout"]["updatemenus"][0]["buttons"]
            ]
            assert labels == ["Play", "Pause"]
            assert app.segmented_control(key="motion_view").value == "二维 + 三维对照"


def test_streamlit_motion_invalid_default_can_load_valid_baseline():
    app = AppTest.from_file(str(APP_PATH), default_timeout=180).run()
    app.radio(key="active_page").set_value(
        app.radio(key="active_page").options[3]
    ).run()
    assert not app.exception
    assert app.session_state["parameters"].e == 1.5
    assert any("K1=1.200" in warning.value for warning in app.warning)
    assert any(button.label == "载入有效基准 V（e=1.0 mm）" for button in app.button)
    app.button(key="motion_load_baseline").click().run()
    assert not app.exception
    assert app.session_state["parameters"].e == 1.0
    assert not any("K1=1.200" in warning.value for warning in app.warning)


def test_streamlit_invalid_modification_offers_restore_to_previous_design():
    app = AppTest.from_file(str(APP_PATH), default_timeout=180).run()
    assert not app.exception
    app.number_input(key="in_Rp").set_value(1.0).run()
    app.number_input(key="in_radial_shift").set_value(-20.0).run()
    assert not app.exception
    assert app.session_state["state_errors"]
    assert app.session_state["parameters"].Rp == 1.0
    assert app.session_state["modification"].radial_shift == 0.0
    assert app.session_state["in_radial_shift"] == -20.0
    assert any("返回上一步" == button.label for button in app.button)
    assert any("Rp+ΔRp" in caption.value for caption in app.caption)

    app.button(key="workspace_restore").click().run()
    assert not app.exception
    assert not app.session_state["state_errors"]
    assert app.session_state["in_radial_shift"] == 0.0
    assert app.session_state["in_Rp"] == 1.0
    assert app.session_state["modification"].radial_shift == 0.0
    assert len(app.get("plotly_chart")) == 1


def test_streamlit_invalid_equal_offset_reports_error_without_exception():
    app = AppTest.from_file(str(APP_PATH), default_timeout=180).run()
    app.number_input(key="in_normal_offset").set_value(3.0).run()
    assert not app.exception
    assert any("rp-δn" in error for error in app.session_state["state_errors"])
    assert app.session_state["modification"].normal_offset == 0.0


def test_streamlit_design_general_tooth_difference_page():
    app = AppTest.from_file(str(APP_PATH), default_timeout=180).run()
    app.number_input(key="in_Zp").set_value(40).run()
    app.number_input(key="in_Zc").set_value(38).run()
    assert app.session_state["parameters"].delta == 2
    app.radio(key="active_page").set_value(
        app.radio(key="active_page").options[2]
    ).run()
    assert not app.exception
    header_values = [header.value for header in app.header]
    assert header_values == ["二维齿廓"]