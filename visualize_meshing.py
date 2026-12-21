import argparse
import webbrowser
from pathlib import Path

import numpy as np
import plotly.graph_objects as go

from core import (
    CycloidParameters,
    OutputPinParameters,
    assess_regularity,
    disc_angle,
    disc_center,
    disc_to_fixed,
    evaluate_profile,
    output_hole_centers,
    output_pin_centers,
    output_radial_clearance,
    output_speed_rpm,
    pin_angles,
    pin_centers_fixed,
    sample_profile,
    transmission_ratio,
)


def circle_points(center, radius, num_points=81):
    angle = np.linspace(0.0, 2.0 * np.pi, num_points)
    return np.column_stack(
        (center[0] + radius * np.cos(angle), center[1] + radius * np.sin(angle))
    )


def joined_paths(paths):
    coordinates = []
    for path in paths:
        coordinates.extend(path)
        coordinates.append((np.nan, np.nan))
    return np.asarray(coordinates, dtype=float)


def meshing_state(theta, parameters, local_profile, output=None):
    fixed_profile = disc_to_fixed(local_profile, theta, parameters)
    contact_parameters = pin_angles(parameters) + theta / parameters.Zc
    local_contacts = evaluate_profile(contact_parameters, parameters).points
    fixed_contacts = disc_to_fixed(local_contacts, theta, parameters)
    center = disc_center(theta, parameters)
    psi = float(disc_angle(theta, parameters))
    marker_length = 0.65 * np.max(np.linalg.norm(local_profile, axis=-1))
    orientation_tip = disc_to_fixed(
        np.array([marker_length, 0.0]), theta, parameters
    )
    state = {
        "profile": np.vstack((fixed_profile, fixed_profile[0])),
        "contacts": fixed_contacts,
        "center": center,
        "eccentric_line": np.array(([0.0, 0.0], center)),
        "orientation_line": np.array((center, orientation_tip)),
        "psi": psi,
    }
    if output is not None:
        pins = output_pin_centers(theta, parameters, output)
        holes = output_hole_centers(theta, parameters, output)
        state.update(
            {
                "output_pins": pins,
                "output_holes": holes,
                "output_pin_circles": joined_paths(
                    [circle_points(pin, output.effective_radius, 61) for pin in pins]
                ),
                "output_hole_circles": joined_paths(
                    [circle_points(hole, output.hole_radius, 61) for hole in holes]
                ),
                "output_relative_circles": joined_paths(
                    [circle_points(hole, parameters.e, 41) for hole in holes]
                ),
            }
        )
    return state


def dynamic_traces(state, show_contacts, output=None, show_output=False):
    profile = state["profile"]
    contacts = state["contacts"]
    center = state["center"]
    eccentric_line = state["eccentric_line"]
    orientation_line = state["orientation_line"]
    traces = [
        go.Scatter(
            x=profile[:, 0],
            y=profile[:, 1],
            mode="lines",
            line={"color": "#0072B2", "width": 2.2},
            name="摆线轮工作齿廓",
            hoverinfo="skip",
        ),
        go.Scatter(
            x=contacts[:, 0] if show_contacts else [],
            y=contacts[:, 1] if show_contacts else [],
            mode="markers",
            marker={"color": "#D55E00", "size": 4},
            name="理论几何切点（非载荷接触）",
            visible=show_contacts,
            hovertemplate="x=%{x:.4f} mm<br>y=%{y:.4f} mm<extra></extra>",
        ),
        go.Scatter(
            x=eccentric_line[:, 0],
            y=eccentric_line[:, 1],
            mode="lines",
            line={"color": "#E69F00", "width": 2},
            name="偏心矢量",
            hoverinfo="skip",
        ),
        go.Scatter(
            x=orientation_line[:, 0],
            y=orientation_line[:, 1],
            mode="lines",
            line={"color": "#CC79A7", "width": 2},
            name="摆线轮自转基准线",
            hoverinfo="skip",
        ),
        go.Scatter(
            x=[center[0]],
            y=[center[1]],
            mode="markers",
            marker={"color": "#0072B2", "size": 9},
            name="摆线轮几何中心",
            hovertemplate="O<sub>c</sub>=(%{x:.4f}, %{y:.4f}) mm<extra></extra>",
        ),
    ]
    output_visible = show_output and output is not None
    if output_visible:
        hole_circles = state["output_hole_circles"]
        pin_circles = state["output_pin_circles"]
        relative_circles = state["output_relative_circles"]
        holes = state["output_holes"]
        pins = state["output_pins"]
    else:
        empty = np.empty((0, 2))
        hole_circles = pin_circles = relative_circles = empty
        holes = pins = empty
    traces.extend(
        [
            go.Scatter(
                x=hole_circles[:, 0],
                y=hole_circles[:, 1],
                mode="lines",
                line={"color": "#9467BD", "width": 1.4},
                name="摆线轮输出孔",
                visible=output_visible,
                hoverinfo="skip",
            ),
            go.Scatter(
                x=pin_circles[:, 0],
                y=pin_circles[:, 1],
                mode="lines",
                line={"color": "#009E73", "width": 1.4},
                name="输出销 / 滚子",
                visible=output_visible,
                hoverinfo="skip",
            ),
            go.Scatter(
                x=relative_circles[:, 0],
                y=relative_circles[:, 1],
                mode="lines",
                line={"color": "#D55E00", "width": 1.2, "dash": "dot"},
                name="销心相对孔心运动圆（半径 e）",
                visible=output_visible,
                hoverinfo="skip",
            ),
            go.Scatter(
                x=holes[:, 0],
                y=holes[:, 1],
                mode="markers",
                marker={"color": "#9467BD", "size": 5},
                name="输出孔中心",
                visible=output_visible,
                hovertemplate="孔心=(%{x:.4f}, %{y:.4f}) mm<extra></extra>",
            ),
            go.Scatter(
                x=pins[:, 0],
                y=pins[:, 1],
                mode="markers",
                marker={"color": "#009E73", "size": 5, "symbol": "circle-open"},
                name="输出销中心",
                visible=output_visible,
                hovertemplate="销心=(%{x:.4f}, %{y:.4f}) mm<extra></extra>",
            ),
        ]
    )
    return traces


def build_figure(
    parameters,
    frames=121,
    samples=1200,
    turns=1.0,
    frame_duration=50,
    input_speed=1500.0,
    show_contacts=True,
    output=None,
    show_output=False,
):
    if frames < 2:
        raise ValueError("frames must be at least 2")
    if samples < 60:
        raise ValueError("samples must be at least 60")
    if not np.isfinite(turns) or turns <= 0.0:
        raise ValueError("turns must be finite and positive")
    if frame_duration < 10:
        raise ValueError("frame_duration must be at least 10 ms")
    if show_output and output is None:
        raise ValueError("output parameters are required when show_output is enabled")

    local_profile = sample_profile(parameters, samples).points
    theta_values = np.linspace(0.0, 2.0 * np.pi * turns, frames)
    initial_state = meshing_state(0.0, parameters, local_profile, output)
    pin_centers = pin_centers_fixed(parameters)
    pin_outlines = joined_paths(
        [circle_points(center, parameters.rp) for center in pin_centers]
    )
    auxiliary = joined_paths(
        [
            circle_points((0.0, 0.0), parameters.Rp, 361),
            circle_points((0.0, 0.0), parameters.e, 121),
        ]
    )
    if show_output:
        output_pin_trajectory = circle_points(
            (0.0, 0.0), output.distribution_radius, 361
        )
        output_hole_trajectory = output_hole_centers(
            theta_values, parameters, output
        )[:, 0, :]
    else:
        output_pin_trajectory = output_hole_trajectory = np.empty((0, 2))

    static_traces = [
        go.Scatter(
            x=pin_outlines[:, 0],
            y=pin_outlines[:, 1],
            mode="lines",
            line={"color": "#666666", "width": 1},
            name="固定针齿",
            hoverinfo="skip",
        ),
        go.Scatter(
            x=pin_centers[:, 0],
            y=pin_centers[:, 1],
            mode="markers",
            marker={"color": "#222222", "size": 4},
            name="针齿中心",
            hovertemplate="x=%{x:.4f} mm<br>y=%{y:.4f} mm<extra></extra>",
        ),
        go.Scatter(
            x=auxiliary[:, 0],
            y=auxiliary[:, 1],
            mode="lines",
            line={"color": "#AAAAAA", "width": 1, "dash": "dash"},
            name="针齿分布圆 / 盘心轨迹",
            hoverinfo="skip",
        ),
        go.Scatter(
            x=output_pin_trajectory[:, 0],
            y=output_pin_trajectory[:, 1],
            mode="lines",
            line={"color": "#009E73", "width": 1, "dash": "dash"},
            name="输出销心固定系轨迹",
            visible=show_output,
            hoverinfo="skip",
        ),
        go.Scatter(
            x=output_hole_trajectory[:, 0],
            y=output_hole_trajectory[:, 1],
            mode="lines",
            line={"color": "#9467BD", "width": 1.2, "dash": "dash"},
            name="1号输出孔心固定系轨迹",
            visible=show_output,
            hoverinfo="skip",
        ),
    ]
    dynamic = dynamic_traces(initial_state, show_contacts, output, show_output)
    dynamic_indices = list(range(len(static_traces), len(static_traces) + len(dynamic)))
    fixed_center = go.Scatter(
        x=[0.0],
        y=[0.0],
        mode="markers",
        marker={"color": "#009E73", "size": 9, "symbol": "cross"},
        name="减速器固定中心",
        hoverinfo="skip",
    )

    regularity = assess_regularity(sample_profile(parameters, 20000), parameters)
    geometry_ok = regularity.short_amplitude_ok and regularity.is_regular
    output_clearance = output_radial_clearance(parameters, output) if show_output else None
    warnings = []
    if not geometry_ok:
        warnings.append("非正则或超出常规短幅条件，可能存在干涉")
    if output_clearance is not None and output_clearance < 0.0:
        warnings.append("输出销孔径向间隙为负")
    status = "；".join(warnings) if warnings else "几何正则性初检通过"
    title = (
        "CycloidGear Designer — 摆线针轮啮合运动"
        f"<br><sup>Zp={parameters.Zp}, Zc={parameters.Zc}, Rp={parameters.Rp:g} mm, "
        f"rp={parameters.rp:g} mm, e={parameters.e:g} mm, K1={parameters.short_amplitude_ratio:.3f}"
        f" | {status}</sup>"
    )

    output_information = (
        f"<br>输出销孔径向间隙 c_o = {output_clearance:.3f} mm"
        if show_output
        else ""
    )

    def information(theta, psi):
        return {
            "xref": "paper",
            "yref": "paper",
            "x": 0.01,
            "y": 0.98,
            "xanchor": "left",
            "yanchor": "top",
            "align": "left",
            "showarrow": False,
            "bgcolor": "rgba(255,255,255,0.82)",
            "bordercolor": "#BBBBBB",
            "borderwidth": 1,
            "font": {"size": 13},
            "text": (
                f"输入角 θ = {np.rad2deg(theta):.2f}°<br>"
                f"摆线轮绝对自转角 ψ = {np.rad2deg(psi):.3f}°<br>"
                f"i = n1/n2 = {transmission_ratio(parameters):.6g}<br>"
                f"n1 = {input_speed:g} rpm → n2 = {output_speed_rpm(input_speed, parameters):.6f} rpm"
                f"{output_information}"
            ),
        }

    animation_frames = []
    slider_steps = []
    for index, theta in enumerate(theta_values):
        state = meshing_state(float(theta), parameters, local_profile, output)
        name = f"{index:04d}"
        animation_frames.append(
            go.Frame(
                name=name,
                data=dynamic_traces(state, show_contacts, output, show_output),
                traces=dynamic_indices,
                layout=go.Layout(
                    annotations=[information(float(theta), state["psi"])]
                ),
            )
        )
        slider_steps.append(
            {
                "label": f"{np.rad2deg(theta):.0f}",
                "method": "animate",
                "args": [
                    [name],
                    {
                        "mode": "immediate",
                        "frame": {"duration": 0, "redraw": True},
                        "transition": {"duration": 0},
                    },
                ],
            }
        )

    figure = go.Figure(
        data=static_traces + dynamic + [fixed_center],
        frames=animation_frames,
    )
    axis_limit = parameters.Rp + parameters.rp + max(4.0, parameters.e)
    figure.update_layout(
        title=title,
        width=1050,
        height=850,
        template="plotly_white",
        legend={"orientation": "h", "y": -0.12, "x": 0.0},
        annotations=[information(0.0, initial_state["psi"])],
        updatemenus=[
            {
                "type": "buttons",
                "direction": "left",
                "x": 1.0,
                "y": 1.12,
                "xanchor": "right",
                "yanchor": "top",
                "buttons": [
                    {
                        "label": "播放",
                        "method": "animate",
                        "args": [
                            None,
                            {
                                "mode": "immediate",
                                "fromcurrent": True,
                                "frame": {
                                    "duration": frame_duration,
                                    "redraw": True,
                                },
                                "transition": {"duration": 0},
                            },
                        ],
                    },
                    {
                        "label": "暂停",
                        "method": "animate",
                        "args": [
                            [None],
                            {
                                "mode": "immediate",
                                "frame": {"duration": 0, "redraw": False},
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
                "x": 0.08,
                "y": 0.02,
                "len": 0.84,
                "currentvalue": {"prefix": "输入角 θ = ", "suffix": "°"},
                "steps": slider_steps,
            }
        ],
    )
    figure.update_xaxes(
        title="X / mm",
        range=[-axis_limit, axis_limit],
        scaleanchor="y",
        scaleratio=1.0,
        zeroline=True,
    )
    figure.update_yaxes(
        title="Y / mm",
        range=[-axis_limit, axis_limit],
        zeroline=True,
    )
    return figure


def parse_args():
    parser = argparse.ArgumentParser(description="摆线针轮真实运动学啮合动画")
    parser.add_argument("--zp", type=int, default=40, help="针齿数")
    parser.add_argument("--zc", type=int, default=39, help="摆线轮齿数")
    parser.add_argument("--rp", type=float, default=50.0, help="针齿分布圆半径 / mm")
    parser.add_argument("--pin-radius", type=float, default=2.0, help="针齿半径 / mm")
    parser.add_argument("--eccentricity", type=float, default=1.0, help="偏心距 / mm")
    parser.add_argument("--thickness", type=float, default=8.0, help="摆线轮厚度 / mm")
    parser.add_argument("--input-speed", type=float, default=1500.0, help="输入转速 / rpm")
    parser.add_argument("--frames", type=int, default=121, help="动画帧数")
    parser.add_argument("--samples", type=int, default=1200, help="齿廓采样点数")
    parser.add_argument("--turns", type=float, default=1.0, help="输入轴转动周数")
    parser.add_argument("--frame-ms", type=int, default=50, help="每帧显示时间 / ms")
    parser.add_argument("--output", type=Path, default=Path("meshing_visualization.html"))
    parser.add_argument("--output-count", type=int, default=8, help="输出销孔数量")
    parser.add_argument("--output-radius", type=float, default=25.0, help="输出销孔分布圆半径 / mm")
    parser.add_argument("--output-pin-radius", type=float, default=4.0, help="输出销半径 / mm")
    parser.add_argument("--output-roller-radius", type=float, default=6.0, help="输出滚子半径 / mm")
    parser.add_argument("--output-hole-radius", type=float, default=7.25, help="输出孔半径 / mm")
    parser.add_argument("--output-phase-deg", type=float, default=0.0, help="首个输出销孔相位 / degree")
    parser.add_argument("--without-output-roller", action="store_true", help="按无滚子输出销计算")
    parser.add_argument("--hide-contacts", action="store_true", help="隐藏理论几何切点")
    parser.add_argument("--hide-output", action="store_true", help="隐藏输出销孔及运动轨迹")
    parser.add_argument("--no-open", action="store_true", help="生成后不自动打开浏览器")
    return parser.parse_args()


def main():
    args = parse_args()
    parameters = CycloidParameters(
        Zp=args.zp,
        Zc=args.zc,
        Rp=args.rp,
        rp=args.pin_radius,
        e=args.eccentricity,
        B=args.thickness,
    )
    output_parameters = OutputPinParameters(
        count=args.output_count,
        distribution_radius=args.output_radius,
        pin_radius=args.output_pin_radius,
        roller_radius=None if args.without_output_roller else args.output_roller_radius,
        hole_radius=args.output_hole_radius,
        phase=np.deg2rad(args.output_phase_deg),
    )
    figure = build_figure(
        parameters,
        frames=args.frames,
        samples=args.samples,
        turns=args.turns,
        frame_duration=args.frame_ms,
        input_speed=args.input_speed,
        show_contacts=not args.hide_contacts,
        output=output_parameters,
        show_output=not args.hide_output,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    figure.write_html(
        args.output,
        include_plotlyjs=True,
        auto_play=False,
        config={"displaylogo": False, "responsive": True},
    )
    print(f"动画已生成: {args.output.resolve()}")
    print(f"传动比 i = {transmission_ratio(parameters):.6g}")
    print(f"输出自转转速 n2 = {output_speed_rpm(args.input_speed, parameters):.6f} rpm")
    if not args.hide_output:
        print(f"输出销孔径向间隙 c_o = {output_radial_clearance(parameters, output_parameters):.6f} mm")
    if not args.no_open:
        webbrowser.open(args.output.resolve().as_uri())


if __name__ == "__main__":
    main()
