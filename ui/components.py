from dataclasses import dataclass, replace

import mapbox_earcut
import numpy as np
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from core import (
    CycloidParameters,
    OutputPinParameters,
    ProfileSample,
    assess_regularity,
    disc_angle,
    disc_center,
    disc_to_fixed,
    evaluate_profile,
    output_hole_centers,
    output_pin_angles,
    output_pin_centers,
    pin_angles,
    pin_centers_disc,
    pin_centers_fixed,
    sample_profile,
    unit_vector,
)
from general_profile import GeneralProfileResult, generate_general_profile
from modification import ModificationParameters, effective_parameters
from storage import DesignProject, ProjectStore, TransmissionSettings
from ui.i18n import tr, translate_error, translate_text


@dataclass(frozen=True)
class DesignComputation:
    parameters: CycloidParameters
    effective_parameters: CycloidParameters
    modification: ModificationParameters
    mode: str
    points: np.ndarray
    sample: ProfileSample | None
    standard_points: np.ndarray | None
    general: GeneralProfileResult | None
    regularity: object | None
    is_usable: bool
    profile_chord_error: float
    warnings: tuple[str, ...]


DEFAULT_PROJECT_STORE = ProjectStore()

DEFAULT_PROJECT_NAMES = ("新建摆线轮方案", "New cycloidal disc design")


def _widget_defaults(parameters):
    return {
        "in_Zp": parameters.Zp,
        "in_Zc": parameters.Zc,
        "in_Rp": parameters.Rp,
        "in_rp": parameters.rp,
        "in_e": parameters.e,
        "in_B": parameters.B,
    }


def _transmission_defaults(settings):
    return {
        "in_speed": settings.input_speed_rpm,
        "in_angle": settings.input_angle_deg,
        "in_torque": settings.rated_torque_nm,
    }


def _modification_defaults(modification):
    return {
        "in_normal_offset": modification.normal_offset,
        "in_radial_shift": modification.radial_shift,
    }


def _output_defaults(output):
    return {
        "in_output_count": output.count,
        "in_output_radius": output.distribution_radius,
        "in_output_pin_radius": output.pin_radius,
        "in_output_no_roller": output.roller_radius is None,
        "in_output_roller_radius": (
            output.roller_radius if output.roller_radius is not None else 6.0
        ),
        "in_output_hole_radius": output.hole_radius,
        "in_output_phase_deg": float(np.rad2deg(output.phase)),
    }


def init_app_state():
    defaults = {
        "parameters": CycloidParameters(),
        "transmission": TransmissionSettings(),
        "modification": ModificationParameters(),
        "output": OutputPinParameters(
            count=8,
            distribution_radius=25.0,
            pin_radius=4.0,
            roller_radius=6.0,
            hole_radius=7.75,
        ),
        "sample_points": 8192,
        "general_bins": 128,
        "verification_poses": 73,
        "contact_tolerance": 0.005,
        "motion_speed_deg_s": 60.0,
        "language": "中文",
        "project_store": DEFAULT_PROJECT_STORE,
        "project_notes": "",
        "state_errors": [],
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value
    default_name = tr(*DEFAULT_PROJECT_NAMES)
    if st.session_state.get("project_name") in DEFAULT_PROJECT_NAMES:
        st.session_state.project_name = default_name
    else:
        st.session_state.setdefault("project_name", default_name)
    for key, value in _widget_defaults(st.session_state.parameters).items():
        st.session_state.setdefault(key, value)
    for key, value in _transmission_defaults(st.session_state.transmission).items():
        st.session_state.setdefault(key, value)
    for key, value in _modification_defaults(st.session_state.modification).items():
        st.session_state.setdefault(key, value)
    for key, value in _output_defaults(st.session_state.output).items():
        st.session_state.setdefault(key, value)


def effective_parameter_error(
    parameters: CycloidParameters,
    modification: ModificationParameters,
) -> str | None:
    effective_pin_radius = parameters.rp - modification.normal_offset
    if effective_pin_radius <= 0.0:
        return (
            tr(f"等距修形量 δn={modification.normal_offset:g} mm 使有效针齿半径 rp-δn={effective_pin_radius:g} mm，必须大于 0",
               f"Normal offset δn={modification.normal_offset:g} mm gives effective pin radius rp-δn={effective_pin_radius:g} mm, which must be positive")
        )
    effective_distribution_radius = parameters.Rp + modification.radial_shift
    if effective_distribution_radius <= 0.0:
        return (
            tr(f"径向移距 ΔRp={modification.radial_shift:g} mm 使有效针齿分布圆半径 Rp+ΔRp={effective_distribution_radius:g} mm，必须大于 0",
               f"Radial shift ΔRp={modification.radial_shift:g} mm gives effective pin distribution radius Rp+ΔRp={effective_distribution_radius:g} mm, which must be positive")
        )
    try:
        effective_parameters(parameters, modification)
    except ValueError as error:
        return translate_error(error)
    return None


def persist_all_state():
    errors = []
    parameters = None
    modification = None
    try:
        parameters = CycloidParameters(
            Zp=st.session_state.in_Zp,
            Zc=st.session_state.in_Zc,
            Rp=st.session_state.in_Rp,
            rp=st.session_state.in_rp,
            e=st.session_state.in_e,
            B=st.session_state.in_B,
        )
    except (TypeError, ValueError) as error:
        errors.append(tr("几何参数无效：", "Invalid geometry parameters: ") + translate_error(error))
    try:
        st.session_state.transmission = TransmissionSettings(
            input_speed_rpm=st.session_state.in_speed,
            input_angle_deg=st.session_state.in_angle,
            rated_torque_nm=st.session_state.in_torque,
        )
    except (TypeError, ValueError) as error:
        errors.append(tr("传动参数无效：", "Invalid transmission parameters: ") + translate_error(error))
    try:
        modification = ModificationParameters(
            normal_offset=st.session_state.in_normal_offset,
            radial_shift=st.session_state.in_radial_shift,
        )
    except (TypeError, ValueError) as error:
        errors.append(tr("修形参数无效：", "Invalid modification parameters: ") + translate_error(error))
    try:
        st.session_state.output = OutputPinParameters(
            count=st.session_state.in_output_count,
            distribution_radius=st.session_state.in_output_radius,
            pin_radius=st.session_state.in_output_pin_radius,
            roller_radius=(
                None
                if st.session_state.in_output_no_roller
                else st.session_state.in_output_roller_radius
            ),
            hole_radius=st.session_state.in_output_hole_radius,
            phase=np.deg2rad(st.session_state.in_output_phase_deg),
        )
    except (TypeError, ValueError) as error:
        errors.append(tr("输出机构参数无效：", "Invalid output mechanism parameters: ") + translate_error(error))
    if parameters is not None and modification is not None:
        effective_error = effective_parameter_error(parameters, modification)
        if effective_error is not None:
            errors.append(tr("修形后几何无效：", "Invalid modified geometry: ") + effective_error)
        else:
            st.session_state.parameters = parameters
            st.session_state.modification = modification
    st.session_state.state_errors = errors


def restore_last_valid_design():
    for key, value in {
        **_widget_defaults(st.session_state.parameters),
        **_modification_defaults(st.session_state.modification),
    }.items():
        st.session_state[key] = value


def render_recovery(key: str):
    st.button(
        tr("返回上一步", "Undo last change"),
        on_click=restore_last_valid_design,
        icon=":material/undo:",
        key=key,
        help=tr("把左侧输入恢复为上一次有效的设计参数和修形参数，然后重新设计", "Restore the last valid design and modification parameters, then redesign"),
    )


def apply_parameters(parameters: CycloidParameters):
    st.session_state.parameters = parameters
    for key, value in _widget_defaults(parameters).items():
        st.session_state[key] = value


def apply_project(project: DesignProject):
    st.session_state.parameters = project.parameters
    st.session_state.transmission = project.transmission
    st.session_state.modification = project.modification
    st.session_state.output = project.output
    st.session_state.project_name = project.name
    st.session_state.project_notes = project.notes
    for key, value in {
        **_widget_defaults(project.parameters),
        **_transmission_defaults(project.transmission),
        **_modification_defaults(project.modification),
        **_output_defaults(project.output),
    }.items():
        st.session_state[key] = value


@st.cache_data(show_spinner=False, max_entries=32)
def _build_design_computation(
    parameters: CycloidParameters,
    modification: ModificationParameters,
    sample_points: int,
    general_bins: int,
) -> DesignComputation:
    effective = effective_parameters(parameters, modification)
    if parameters.delta == 1:
        sample = sample_profile(effective, sample_points)
        regularity = assess_regularity(sample, effective)
        standard_points = None
        if modification != ModificationParameters():
            standard_points = sample_profile(parameters, sample_points).points
        chords = np.linalg.norm(
            np.roll(sample.points, -1, axis=0) - sample.points,
            axis=-1,
        )
        sagitta = np.abs(sample.curvature) * chords**2 / 8.0
        chord_error = float(np.max(sagitta))
        warnings = []
        if not regularity.short_amplitude_ok:
            warnings.append("K1 ≥ 1，不满足常规短幅内侧支条件")
        if not regularity.is_regular:
            warnings.append("S/h 检查未通过，齿廓可能奇异")
        return DesignComputation(
            parameters=parameters,
            effective_parameters=effective,
            modification=modification,
            mode="Δ=1 标准包络",
            points=sample.points,
            sample=sample,
            standard_points=standard_points,
            general=None,
            regularity=regularity,
            is_usable=regularity.is_regular and regularity.short_amplitude_ok,
            profile_chord_error=chord_error,
            warnings=tuple(warnings),
        )

    general = generate_general_profile(
        effective,
        bins_per_tooth=general_bins,
        samples_per_bin=4,
    )
    return DesignComputation(
        parameters=parameters,
        effective_parameters=effective,
        modification=modification,
        mode=f"Δ={parameters.delta} 一般齿廓（实验）",
        points=general.points,
        sample=None,
        standard_points=None,
        general=general,
        regularity=None,
        is_usable=general.is_usable_candidate,
        profile_chord_error=general.polyline_sagitta_estimate,
        warnings=general.warnings,
    )


def build_design_computation(*args):
    computation = _build_design_computation(*args)
    return replace(
        computation,
        mode=translate_text(computation.mode),
        warnings=tuple(translate_text(warning) for warning in computation.warnings),
    )


def join_circles(centers, radius, count=61):
    angles = np.linspace(0.0, 2.0 * np.pi, count)
    coordinates = []
    for center in centers:
        coordinates.extend(
            np.column_stack(
                (
                    center[0] + radius * np.cos(angles),
                    center[1] + radius * np.sin(angles),
                )
            )
        )
        coordinates.append((np.nan, np.nan))
    return np.asarray(coordinates)


def profile_figure(computation, show_pins=True, show_standard=True):
    parameters = computation.parameters
    pin_centers = pin_centers_disc(0.0, parameters)
    radii = np.linalg.norm(computation.points, axis=-1)
    limit = max(parameters.Rp + parameters.rp + 4.0, float(np.max(radii)) + 4.0)
    figure = go.Figure()
    if show_pins:
        pin_outlines = join_circles(pin_centers, parameters.rp)
        figure.add_trace(
            go.Scatter(
                x=pin_outlines[:, 0],
                y=pin_outlines[:, 1],
                mode="lines",
                line={"color": "#666666", "width": 1},
                name=tr("固定针齿（零位相对盘系）", "Fixed pins (zero position in disc frame)"),
                hoverinfo="skip",
            )
        )
        figure.add_trace(
            go.Scatter(
                x=pin_centers[:, 0],
                y=pin_centers[:, 1],
                mode="markers",
                marker={"color": "#222222", "size": 4},
                name=tr("针齿中心", "Pin centers"),
            )
        )
        angles = np.linspace(0.0, 2.0 * np.pi, 361)
        figure.add_trace(
            go.Scatter(
                x=parameters.Rp * np.cos(angles),
                y=parameters.Rp * np.sin(angles),
                mode="lines",
                line={"color": "#AAAAAA", "width": 1, "dash": "dash"},
                name=tr("针齿分布圆", "Pin pitch circle"),
                hoverinfo="skip",
            )
        )
    if show_standard and computation.standard_points is not None:
        standard = computation.standard_points
        figure.add_trace(
            go.Scatter(
                x=np.r_[standard[:, 0], standard[0, 0]],
                y=np.r_[standard[:, 1], standard[0, 1]],
                mode="lines",
                line={"color": "#999999", "width": 1.2, "dash": "dash"},
                name=tr("标准齿廓", "Standard profile"),
                hoverinfo="skip",
            )
        )
    points = computation.points
    figure.add_trace(
        go.Scatter(
            x=np.r_[points[:, 0], points[0, 0]],
            y=np.r_[points[:, 1], points[0, 1]],
            mode="lines",
            line={"color": "#0072B2", "width": 2.2},
            name=tr("工作齿廓", "Working profile"),
        )
    )
    figure.update_layout(
        title=(
            f"{computation.mode} | Zp={parameters.Zp}, Zc={parameters.Zc}, "
            f"e={parameters.e:g} mm | {tr('可用候选', 'Usable candidate') if computation.is_usable else tr('需检查', 'Check required')}"
        ),
        template="plotly_white",
        height=680,
        legend={"orientation": "h", "y": -0.12},
        margin={"l": 40, "r": 20, "t": 60, "b": 40},
    )
    figure.update_xaxes(title=tr("盘系 X / mm", "Disc-frame X / mm"), range=[-limit, limit], scaleanchor="y", scaleratio=1)
    figure.update_yaxes(title=tr("盘系 Y / mm", "Disc-frame Y / mm"), range=[-limit, limit])
    return figure


def _cylinder_mesh(centers, radius, z_bottom, z_top, segments=20):
    vertices = []
    faces = []
    angles = np.linspace(0.0, 2.0 * np.pi, segments, endpoint=False)
    for center in centers:
        base = len(vertices)
        for z_value in (z_bottom, z_top):
            for angle in angles:
                vertices.append(
                    (
                        float(center[0] + radius * np.cos(angle)),
                        float(center[1] + radius * np.sin(angle)),
                        float(z_value),
                    )
                )
        bottom_center = len(vertices)
        vertices.append((float(center[0]), float(center[1]), float(z_bottom)))
        top_center = len(vertices)
        vertices.append((float(center[0]), float(center[1]), float(z_top)))
        for index in range(segments):
            next_index = (index + 1) % segments
            bottom_index = base + index
            bottom_next = base + next_index
            top_index = base + segments + index
            top_next = base + segments + next_index
            faces.extend(
                (
                    (bottom_index, bottom_next, top_next),
                    (bottom_index, top_next, top_index),
                    (bottom_center, bottom_next, bottom_index),
                    (top_center, top_index, top_next),
                )
            )
    return np.asarray(vertices, dtype=float), np.asarray(faces, dtype=int)


def _disc_mesh(points, thickness):
    step = max(1, len(points) // 720)
    boundary = points[::step]
    count = len(boundary)
    vertices = np.vstack(
        (
            np.column_stack((boundary, np.zeros(count))),
            np.column_stack((boundary, np.full(count, thickness))),
            np.array([[0.0, 0.0, 0.0], [0.0, 0.0, thickness]]),
        )
    )
    bottom_center = 2 * count
    top_center = 2 * count + 1
    faces = []
    for index in range(count):
        next_index = (index + 1) % count
        faces.extend(
            (
                (bottom_center, next_index, index),
                (top_center, count + index, count + next_index),
                (index, next_index, count + next_index),
                (index, count + next_index, count + index),
            )
        )
    return vertices, np.asarray(faces, dtype=int), boundary


@st.cache_data(max_entries=16)
def _plate_mesh(
    points,
    thickness,
    hole_centers,
    hole_radius,
    boundary_points=480,
    hole_segments=32,
):
    step = max(1, int(np.ceil(len(points) / boundary_points)))
    boundary = np.asarray(points[::step], dtype=float)
    signed_area = 0.5 * float(
        np.sum(
            boundary[:, 0] * np.roll(boundary[:, 1], -1)
            - boundary[:, 1] * np.roll(boundary[:, 0], -1)
        )
    )
    if signed_area < 0.0:
        boundary = boundary[::-1]
    angles = -np.linspace(0.0, 2.0 * np.pi, hole_segments, endpoint=False)
    rings = [boundary]
    for center in hole_centers:
        rings.append(
            np.asarray(center, dtype=float)
            + hole_radius * np.column_stack((np.cos(angles), np.sin(angles)))
        )
    ring_ends = np.cumsum([len(ring) for ring in rings], dtype=np.uint32)
    planar = np.vstack(rings)
    triangles = mapbox_earcut.triangulate_float64(planar, ring_ends).reshape(-1, 3)
    for index, triangle in enumerate(triangles):
        a, b, c = planar[triangle]
        if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) < 0.0:
            triangles[index] = triangle[[0, 2, 1]]
    count = len(planar)
    vertices = np.vstack(
        (
            np.column_stack((planar, np.zeros(count))),
            np.column_stack((planar, np.full(count, thickness))),
        )
    )
    faces = []
    for triangle in triangles:
        bottom, middle, top = map(int, triangle)
        faces.extend(
            (
                (bottom, top, middle),
                (count + bottom, count + middle, count + top),
            )
        )
    offset = 0
    for ring in rings:
        for index in range(len(ring)):
            current = offset + index
            following = offset + (index + 1) % len(ring)
            faces.extend(
                (
                    (current, following, count + following),
                    (current, count + following, count + current),
                )
            )
        offset += len(ring)
    return vertices, np.asarray(faces, dtype=int), boundary


def _mesh_trace(vertices, faces, name, color, opacity=1.0):
    return go.Mesh3d(
        x=vertices[:, 0],
        y=vertices[:, 1],
        z=vertices[:, 2],
        i=faces[:, 0],
        j=faces[:, 1],
        k=faces[:, 2],
        color=color,
        opacity=opacity,
        flatshading=False,
        lighting={"ambient": 0.55, "diffuse": 0.8, "specular": 0.3, "roughness": 0.5},
        name=name,
        showlegend=False,
        hoverinfo="skip",
    )


def model_3d_figure(computation, show_pins=True, show_output=True):
    parameters = computation.parameters
    output = st.session_state.output
    vertices, faces, boundary = _disc_mesh(
        computation.points, parameters.B
    )
    figure = go.Figure(
        go.Mesh3d(
            x=vertices[:, 0],
            y=vertices[:, 1],
            z=vertices[:, 2],
            i=faces[:, 0],
            j=faces[:, 1],
            k=faces[:, 2],
            color="#0B78B7",
            opacity=0.96,
            flatshading=True,
            lighting={
                "ambient": 0.55,
                "diffuse": 0.8,
                "specular": 0.35,
                "roughness": 0.55,
            },
            name=tr("摆线轮", "Cycloidal disc"),
            showlegend=True,
        )
    )
    outline = np.vstack((boundary, boundary[0]))
    figure.add_trace(
        go.Scatter3d(
            x=outline[:, 0],
            y=outline[:, 1],
            z=np.full(len(outline), parameters.B + 0.02),
            mode="lines",
            line={"color": "#66D3FF", "width": 3},
            name=tr("齿廓边线", "Profile outline"),
            showlegend=False,
        )
    )
    if show_pins:
        pin_centers = pin_centers_disc(0.0, parameters)
        pin_vertices, pin_faces = _cylinder_mesh(
            pin_centers,
            parameters.rp,
            -0.4,
            parameters.B + 0.4,
            segments=16,
        )
        figure.add_trace(
            go.Mesh3d(
                x=pin_vertices[:, 0],
                y=pin_vertices[:, 1],
                z=pin_vertices[:, 2],
                i=pin_faces[:, 0],
                j=pin_faces[:, 1],
                k=pin_faces[:, 2],
                color="#E9A25D",
                opacity=1.0,
                flatshading=True,
                name=tr("针齿", "Pins"),
                showlegend=True,
            )
        )
    if show_output:
        hole_centers = output.distribution_radius * unit_vector(
            output_pin_angles(output)
        )
        hole_vertices, hole_faces = _cylinder_mesh(
            hole_centers,
            output.hole_radius,
            -0.05,
            parameters.B + 0.05,
            segments=24,
        )
        figure.add_trace(
            go.Mesh3d(
                x=hole_vertices[:, 0],
                y=hole_vertices[:, 1],
                z=hole_vertices[:, 2],
                i=hole_faces[:, 0],
                j=hole_faces[:, 1],
                k=hole_faces[:, 2],
                color="#3B214F",
                opacity=1.0,
                flatshading=True,
                name=tr("输出孔", "Output holes"),
                showlegend=True,
            )
        )
    extent = max(
        parameters.Rp + parameters.rp,
        output.distribution_radius + output.hole_radius,
    )
    figure.update_layout(
        height=720,
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        paper_bgcolor="rgba(0,0,0,0)",
        scene={
            "xaxis": {"visible": False, "range": [-extent, extent]},
            "yaxis": {"visible": False, "range": [-extent, extent]},
            "zaxis": {"visible": False, "range": [-5, parameters.B + 5]},
            "aspectmode": "manual",
            "aspectratio": {"x": 1.0, "y": 1.0, "z": 0.3},
            "camera": {"eye": {"x": 1.35, "y": 1.35, "z": 0.85}},
            "bgcolor": "rgba(0,0,0,0)",
        },
        legend={"orientation": "h", "y": 0.02, "x": 0.02},
    )
    return figure


def _display_profile(points, max_points=800):
    step = max(1, int(np.ceil(len(points) / max_points)))
    reduced = np.asarray(points[::step], dtype=float)
    return np.vstack((reduced, reduced[:1]))


def _apply_animation_controls(figure, angles_deg, frames, speed_deg_s, height, right_margin=20):
    frame_ms = max(10.0, 1000.0 * (360.0 / len(angles_deg)) / float(speed_deg_s))
    figure.update_layout(
        height=height,
        margin={"l": 40, "r": right_margin, "t": 70, "b": 70},
        updatemenus=[
            {
                "type": "buttons",
                "direction": "left",
                "x": 0.0,
                "xanchor": "left",
                "y": 1.16,
                "yanchor": "top",
                "showactive": False,
                "buttons": [
                    {
                        "label": tr("播放", "Play"),
                        "method": "animate",
                        "args": [
                            None,
                            {
                                "frame": {"redraw": False, "duration": frame_ms},
                                "fromcurrent": True,
                                "transition": {"duration": frame_ms, "easing": "linear"},
                            },
                        ],
                    },
                    {
                        "label": tr("暂停", "Pause"),
                        "method": "animate",
                        "args": [
                            [None],
                            {
                                "mode": "immediate",
                                "frame": {"redraw": False, "duration": 0},
                                "transition": {"duration": 0},
                            },
                        ],
                    },
                ],
            }
        ],
        sliders=[
            {
                "active": 0,
                "xanchor": "left",
                "yanchor": "top",
                "currentvalue": {"prefix": tr("输入角 θ = ", "Input angle θ = "), "suffix": "°"},
                "steps": [
                    {
                        "method": "animate",
                        "label": f"{angle_deg:.0f}" if angle_deg % 30 == 0 else "",
                        "args": [
                            [frame["name"]],
                            {
                                "mode": "immediate",
                                "frame": {"redraw": False, "duration": 0},
                                "transition": {"duration": 0},
                            },
                        ],
                    }
                    for angle_deg, frame in zip(angles_deg, frames)
                ],
            }
        ],
    )
    figure.frames = frames


def motion_animation_figure(
    computation,
    show_output=True,
    speed_deg_s=60.0,
    frame_count=72,
    show_contacts=True,
    show_orbit=True,
):
    angles_deg = np.linspace(0.0, 360.0, frame_count, endpoint=False)
    figure = motion_figure(
        computation,
        0.0,
        show_output=show_output,
        show_contacts=show_contacts,
        show_orbit=show_orbit,
    )
    initial_state = _motion_state(computation, 0.0, show_output, show_contacts)
    displayed_names = {
        _motion_trace_name(name): name for name in MOTION_TRACE_ORDER if name in initial_state
    }
    dynamic_indices = [
        index
        for index, trace in enumerate(figure.data)
        if trace.name in displayed_names
    ]
    dynamic_names = [displayed_names[figure.data[index].name] for index in dynamic_indices]
    frames = []
    for angle_deg in angles_deg:
        state = _motion_state(
            computation,
            np.deg2rad(angle_deg),
            show_output=show_output,
            show_contacts=show_contacts,
        )
        frames.append(
            {
                "name": f"{angle_deg:.1f}",
                "data": [
                    {"x": state[name][:, 0], "y": state[name][:, 1]}
                    for name in dynamic_names
                ],
                "traces": dynamic_indices,
            }
        )

    figure.update_layout(
        title={
            "text": tr(
                f"啮合运动动画 | {frame_count} 帧/转 | 拖动下方滑块可定位输入角",
                f"Meshing motion | {frame_count} frames/rev | Drag the slider to set the input angle",
            ),
            "x": 0.5,
            "xanchor": "center",
        },
        legend={
            "orientation": "v",
            "x": 1.02,
            "xanchor": "left",
            "y": 1.0,
            "yanchor": "top",
        },
    )
    _apply_animation_controls(
        figure, angles_deg, frames, speed_deg_s, height=720, right_margin=150
    )
    return figure


def motion_comparison_figure(
    computation,
    input_angle_deg,
    show_output=True,
    show_contacts=True,
    show_orbit=True,
):
    parameters = computation.parameters
    output = st.session_state.output
    theta = np.deg2rad(input_angle_deg)
    figure_2d = motion_figure(
        computation,
        input_angle_deg,
        show_output=False,
        show_contacts=show_contacts,
        show_orbit=show_orbit,
    )
    figure = make_subplots(
        rows=1,
        cols=2,
        specs=[[{"type": "xy"}, {"type": "scene"}]],
        column_widths=[1.0, 1.0],
        horizontal_spacing=0.08,
        subplot_titles=(
            tr("二维数学模型｜齿廓与啮合切点", "2D mathematical model | Profile and contact points"),
            tr("三维实体模型", "3D solid model"),
        ),
    )
    for trace in figure_2d.data:
        figure.add_trace(trace, row=1, col=1)

    pin_vertices, pin_faces = _cylinder_mesh(
        pin_centers_fixed(parameters),
        parameters.rp,
        -0.4,
        parameters.B + 0.4,
        segments=20,
    )
    figure.add_trace(
        _mesh_trace(pin_vertices, pin_faces, tr("三维固定针齿", "3D fixed pins"), "#B9C0C7"), row=1, col=2
    )
    local_holes = output.distribution_radius * unit_vector(output_pin_angles(output))
    plate_vertices, plate_faces, boundary = _plate_mesh(
        computation.points,
        parameters.B,
        local_holes,
        output.hole_radius,
        boundary_points=480,
        hole_segments=32,
    )
    plate_vertices = plate_vertices.copy()
    plate_vertices[:, :2] = disc_to_fixed(plate_vertices[:, :2], theta, parameters)
    figure.add_trace(
        _mesh_trace(plate_vertices, plate_faces, tr("三维摆线轮", "3D cycloidal disc"), "#1684C7"),
        row=1,
        col=2,
    )
    if show_output:
        output_vertices, output_faces = _cylinder_mesh(
            output_pin_centers(theta, parameters, output),
            output.effective_radius,
            -0.6,
            parameters.B + 0.6,
            segments=24,
        )
        figure.add_trace(
            _mesh_trace(output_vertices, output_faces, tr("三维输出销", "3D output pins"), "#59B98A"),
            row=1,
            col=2,
        )
    outline_2d = disc_to_fixed(boundary, theta, parameters)
    outline = np.column_stack((outline_2d, np.full(len(outline_2d), parameters.B + 0.02)))
    figure.add_trace(
        go.Scatter3d(
            x=outline[:, 0],
            y=outline[:, 1],
            z=outline[:, 2],
            mode="lines",
            line={"color": "#9BE5FF", "width": 2.5},
            name=tr("三维齿廓边线", "3D profile outline"),
            showlegend=False,
            hoverinfo="skip",
        ),
        row=1,
        col=2,
    )

    limit = parameters.Rp + parameters.rp + 4.0
    extent = max(
        parameters.Rp + parameters.rp,
        output.distribution_radius + output.hole_radius,
    )
    figure.update_xaxes(
        title=tr("固定系 X / mm", "Fixed-frame X / mm"),
        range=[-limit, limit],
        scaleanchor="y",
        scaleratio=1,
        row=1,
        col=1,
    )
    figure.update_yaxes(title=tr("固定系 Y / mm", "Fixed-frame Y / mm"), range=[-limit, limit], row=1, col=1)
    figure.update_layout(
        template="plotly_white",
        showlegend=False,
        uirevision="motion-comparison",
        height=720,
        margin={"l": 40, "r": 20, "t": 80, "b": 50},
        scene={
            "xaxis": {"visible": False, "range": [-extent, extent]},
            "yaxis": {"visible": False, "range": [-extent, extent]},
            "zaxis": {"visible": False, "range": [-2, parameters.B + 2]},
            "aspectmode": "manual",
            "aspectratio": {"x": 1.0, "y": 1.0, "z": 0.28},
            "camera": {"eye": {"x": 1.25, "y": 1.25, "z": 1.05}},
        },
    )
    return figure


def motion_comparison_animation_figure(
    computation,
    show_output=True,
    show_contacts=True,
    show_orbit=True,
    speed_deg_s=60.0,
    frame_count=72,
):
    parameters = computation.parameters
    output = st.session_state.output
    figure = motion_comparison_figure(
        computation,
        0.0,
        show_output=show_output,
        show_contacts=show_contacts,
        show_orbit=show_orbit,
    )
    plate_name = tr("三维摆线轮", "3D cycloidal disc")
    output_name = tr("三维输出销", "3D output pins")
    outline_name = tr("三维齿廓边线", "3D profile outline")
    displayed_motion_names = {
        _motion_trace_name(name): name for name in MOTION_TRACE_ORDER
    }
    dynamic_names = set(displayed_motion_names) | {
        plate_name,
        output_name,
        outline_name,
    }
    dynamic_indices = [
        index
        for index, trace in enumerate(figure.data)
        if trace.name in dynamic_names
    ]

    local_holes = output.distribution_radius * unit_vector(output_pin_angles(output))
    local_plate, plate_faces, boundary = _plate_mesh(
        computation.points,
        parameters.B,
        local_holes,
        output.hole_radius,
        boundary_points=480,
        hole_segments=32,
    )
    angles_deg = np.linspace(0.0, 360.0, frame_count, endpoint=False)
    frames = []
    for angle_deg in angles_deg:
        theta = np.deg2rad(angle_deg)
        state = _motion_state(
            computation,
            theta,
            show_output=False,
            show_contacts=show_contacts,
        )
        plate_vertices = local_plate.copy()
        plate_vertices[:, :2] = disc_to_fixed(plate_vertices[:, :2], theta, parameters)
        outline_2d = disc_to_fixed(boundary, theta, parameters)
        outline = np.column_stack(
            (outline_2d, np.full(len(outline_2d), parameters.B + 0.02))
        )
        output_vertices = None
        if show_output:
            output_vertices, _ = _cylinder_mesh(
                output_pin_centers(theta, parameters, output),
                output.effective_radius,
                -0.6,
                parameters.B + 0.6,
                segments=24,
            )

        frame_data = []
        for index in dynamic_indices:
            base_trace = figure.data[index]
            if base_trace.name in displayed_motion_names:
                coordinates = state[displayed_motion_names[base_trace.name]]
                trace = go.Scatter(base_trace)
                trace.x = coordinates[:, 0]
                trace.y = coordinates[:, 1]
            elif base_trace.name == plate_name:
                trace = go.Mesh3d(base_trace)
                trace.x = plate_vertices[:, 0]
                trace.y = plate_vertices[:, 1]
                trace.z = plate_vertices[:, 2]
                trace.i = plate_faces[:, 0]
                trace.j = plate_faces[:, 1]
                trace.k = plate_faces[:, 2]
            elif base_trace.name == output_name:
                trace = go.Mesh3d(base_trace)
                trace.x = output_vertices[:, 0]
                trace.y = output_vertices[:, 1]
                trace.z = output_vertices[:, 2]
            else:
                trace = go.Scatter3d(base_trace)
                trace.x = outline[:, 0]
                trace.y = outline[:, 1]
                trace.z = outline[:, 2]
            frame_data.append(trace)
        frames.append(
            go.Frame(
                name=f"{angle_deg:.1f}",
                data=frame_data,
                traces=dynamic_indices,
            )
        )

    _apply_animation_controls(
        figure,
        angles_deg,
        frames,
        speed_deg_s,
        height=720,
        right_margin=20,
    )
    return figure


MOTION_TRACE_ORDER = (
    "摆线轮",
    "啮合切点",
    "偏心矢量",
    "自转基准线",
    "盘心",
    "输出孔",
    "输出销/滚子",
)

MOTION_TRACE_LABELS = {
    "摆线轮": ("摆线轮", "Cycloidal disc"),
    "啮合切点": ("啮合切点", "Contact points"),
    "偏心矢量": ("偏心矢量", "Eccentricity vector"),
    "自转基准线": ("自转基准线", "Rotation reference"),
    "盘心": ("盘心", "Disc center"),
    "输出孔": ("输出孔", "Output holes"),
    "输出销/滚子": ("输出销/滚子", "Output pins / rollers"),
}


def _motion_trace_name(name):
    return tr(*MOTION_TRACE_LABELS[name])


MOTION_TRACE_STYLES = {
    "摆线轮": {"mode": "lines", "line": {"color": "#0072B2", "width": 2.2}},
    "啮合切点": {"mode": "markers", "marker": {"color": "#D55E00", "size": 5}},
    "偏心矢量": {"mode": "lines", "line": {"color": "#E69F00", "width": 2}},
    "自转基准线": {"mode": "lines", "line": {"color": "#CC79A7", "width": 2}},
    "盘心": {"mode": "markers", "marker": {"color": "#0072B2", "size": 9}},
    "输出孔": {
        "mode": "lines",
        "line": {"color": "#9467BD", "width": 1.2},
        "hoverinfo": "skip",
    },
    "输出销/滚子": {
        "mode": "lines",
        "line": {"color": "#009E73", "width": 1.2},
        "hoverinfo": "skip",
    },
}


def _contact_points(computation, theta):
    if computation.sample is None:
        return None
    effective = computation.effective_parameters
    try:
        local = evaluate_profile(
            pin_angles(effective) + theta / effective.Zc, effective
        ).points
    except (NotImplementedError, ValueError):
        return np.empty((0, 2))
    return disc_to_fixed(local, theta, computation.parameters)


def _motion_state(computation, theta, show_output, show_contacts):
    parameters = computation.parameters
    output = st.session_state.output
    center = disc_center(theta, parameters)
    marker_length = 0.65 * float(np.max(np.linalg.norm(computation.points, axis=-1)))
    orientation_tip = disc_to_fixed(np.array([marker_length, 0.0]), theta, parameters)
    state = {
        "摆线轮": disc_to_fixed(_display_profile(computation.points), theta, parameters),
        "偏心矢量": np.array([[0.0, 0.0], center]),
        "自转基准线": np.array([center, orientation_tip]),
        "盘心": np.array([center]),
    }
    if show_contacts:
        contacts = _contact_points(computation, theta)
        if contacts is not None:
            state["啮合切点"] = contacts
    if show_output:
        state["输出孔"] = join_circles(
            output_hole_centers(theta, parameters, output),
            output.hole_radius,
            count=41,
        )
        state["输出销/滚子"] = join_circles(
            output_pin_centers(theta, parameters, output),
            output.effective_radius,
            count=41,
        )
    return state


def motion_figure(
    computation,
    input_angle_deg,
    show_output=True,
    show_contacts=True,
    show_orbit=True,
):
    parameters = computation.parameters
    theta = np.deg2rad(input_angle_deg)
    psi = float(disc_angle(theta, parameters))
    limit = parameters.Rp + parameters.rp + 4.0
    figure = go.Figure()
    pin_outlines = join_circles(pin_centers_fixed(parameters), parameters.rp)
    figure.add_trace(
        go.Scatter(
            x=pin_outlines[:, 0],
            y=pin_outlines[:, 1],
            mode="lines",
            line={"color": "#666666", "width": 1},
            name=tr("固定针齿", "Fixed pins"),
            hoverinfo="skip",
        )
    )
    if show_orbit:
        angles = np.linspace(0.0, 2.0 * np.pi, 361)
        figure.add_trace(
            go.Scatter(
                x=parameters.Rp * np.cos(angles),
                y=parameters.Rp * np.sin(angles),
                mode="lines",
                line={"color": "#AAAAAA", "width": 1, "dash": "dash"},
                name=tr("针齿分布圆", "Pin pitch circle"),
                hoverinfo="skip",
            )
        )
        figure.add_trace(
            go.Scatter(
                x=parameters.e * np.cos(angles),
                y=parameters.e * np.sin(angles),
                mode="lines",
                line={"color": "#E69F00", "width": 1, "dash": "dot"},
                name=tr("盘心轨迹", "Disc center orbit"),
                hoverinfo="skip",
            )
        )
    state = _motion_state(computation, theta, show_output, show_contacts)
    for name in MOTION_TRACE_ORDER:
        if name not in state:
            continue
        coordinates = state[name]
        figure.add_trace(
            go.Scatter(
                x=coordinates[:, 0],
                y=coordinates[:, 1],
                name=_motion_trace_name(name),
                **MOTION_TRACE_STYLES[name],
            )
        )
    figure.update_layout(
        title=f"θ={input_angle_deg:.2f}° | ψ={np.rad2deg(psi):.3f}°",
        template="plotly_white",
        height=650,
        legend={"orientation": "h", "y": -0.14},
    )
    figure.update_xaxes(title=tr("固定系 X / mm", "Fixed-frame X / mm"), range=[-limit, limit], scaleanchor="y", scaleratio=1)
    figure.update_yaxes(title=tr("固定系 Y / mm", "Fixed-frame Y / mm"), range=[-limit, limit])
    return figure