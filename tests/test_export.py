import csv
from dataclasses import replace

import numpy as np
import pytest

from core import CycloidParameters, sample_profile
from export import export_coordinates_csv, export_profile_csv, export_profile_dxf


def read_csv_rows(path):
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = [
            row
            for row in csv.reader(handle)
            if row and not row[0].startswith("#")
        ]
    return rows[0], rows[1:]


@pytest.fixture(scope="module")
def profile():
    return sample_profile(CycloidParameters(e=1.0), num_points=1024)


def test_profile_csv_roundtrip_and_closure(tmp_path, profile):
    path = tmp_path / "profile.csv"
    result = export_profile_csv(path, profile)
    header, rows = read_csv_rows(path)
    assert result.row_count == 1025
    assert result.closed
    assert result.columns == tuple(header)
    assert len(rows) == 1025
    assert float(rows[0][1]) == 0.0
    assert float(rows[-1][1]) == pytest.approx(2.0 * np.pi)
    assert float(rows[-1][2]) == pytest.approx(float(rows[0][2]))
    assert float(rows[-1][3]) == pytest.approx(float(rows[0][3]))
    assert np.max(
        np.abs(
            np.array([[float(row[2]), float(row[3])] for row in rows[:-1]])
            - profile.points
        )
    ) < 1e-10
    assert np.max(
        np.abs(
            np.array([float(row[4]) for row in rows[:-1]])
            - profile.curvature
        )
    ) < 1e-12
    raw = path.read_text(encoding="utf-8-sig")
    assert "\r" not in raw
    assert "# closed: true" in raw
    assert "# point_count: 1024" in raw


def test_coordinate_csv_open_and_closed(tmp_path):
    points = np.array(
        [
            [0.0, 0.0],
            [1.0, 0.0],
            [1.0, 1.0],
            [0.0, 1.0],
        ]
    )
    open_path = tmp_path / "open.csv"
    open_result = export_coordinates_csv(open_path, points, close_curve=False)
    _, open_rows = read_csv_rows(open_path)
    assert open_result.row_count == 4
    assert len(open_rows) == 4

    closed_path = tmp_path / "closed.csv"
    closed_result = export_coordinates_csv(closed_path, points, close_curve=True)
    _, closed_rows = read_csv_rows(closed_path)
    assert closed_result.row_count == 5
    assert closed_rows[-1][1:] == closed_rows[0][1:]


def test_csv_metadata_cannot_override_reserved_fields_or_inject_rows(tmp_path):
    points = np.array(
        [
            [0.0, 0.0],
            [1.0, 0.0],
            [1.0, 1.0],
            [0.0, 1.0],
        ]
    )
    path = tmp_path / "metadata.csv"
    export_coordinates_csv(
        path,
        points,
        metadata={"note": "ok", "closed": False, "point_count": 999},
    )
    raw = path.read_text(encoding="utf-8-sig")
    assert "# note: ok" in raw
    assert "# closed: true" in raw
    assert "# point_count: 4" in raw
    assert "# closed: False" not in raw

    with pytest.raises(ValueError, match="newlines"):
        export_coordinates_csv(
            tmp_path / "injected.csv",
            points,
            metadata={"note": "line1\nINJECTED,1,2"},
        )


def test_profile_csv_handles_open_profile_and_nonfinite_curvature(tmp_path, profile):
    open_path = tmp_path / "open_profile.csv"
    open_result = export_profile_csv(open_path, profile, close_curve=False)
    _, open_rows = read_csv_rows(open_path)
    assert open_result.row_count == 1024
    assert len(open_rows) == 1024

    curvature = profile.curvature.copy()
    curvature[3] = np.inf
    nonfinite_profile = replace(profile, curvature=curvature)
    nonfinite_path = tmp_path / "nonfinite.csv"
    nonfinite_result = export_profile_csv(nonfinite_path, nonfinite_profile)
    _, rows = read_csv_rows(nonfinite_path)
    assert nonfinite_result.nonfinite_curvature_count == 1
    assert rows[3][4] == ""
    assert "# nonfinite_curvature_count: 1" in nonfinite_path.read_text(
        encoding="utf-8-sig"
    )


def test_csv_rejects_invalid_options(tmp_path):
    points = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0]])
    with pytest.raises(TypeError, match="close_curve"):
        export_coordinates_csv(tmp_path / "bad.csv", points, close_curve="yes")
    with pytest.raises(ValueError, match="coordinate_system"):
        export_coordinates_csv(tmp_path / "bad.csv", points, coordinate_system="")


def test_dxf_export_is_mm_closed_and_readback_matches(tmp_path, profile):
    path = tmp_path / "profile.dxf"
    result = export_profile_dxf(path, profile.points)
    assert path.is_file()
    assert result.vertex_count == 1024
    assert result.readback.unit_code == 4
    assert result.readback.measurement == 1
    assert result.readback.layer == "CYCLOID_PROFILE"
    assert result.readback.entity_count == 1
    assert result.readback.vertex_count == 1024
    assert result.readback.closed
    assert result.readback.max_coordinate_error <= 1e-9

    with pytest.raises(FileExistsError):
        export_profile_dxf(path, profile.points)
    overwritten = export_profile_dxf(path, profile.points, overwrite=True)
    assert overwritten.readback.closed


def test_dxf_removes_explicit_closing_vertex(tmp_path):
    points = np.array(
        [
            [0.0, 0.0],
            [10.0, 0.0],
            [10.0, 10.0],
            [0.0, 10.0],
            [0.0, 0.0],
        ]
    )
    result = export_profile_dxf(tmp_path / "square.dxf", points)
    assert result.vertex_count == 4
    assert result.readback.closed


def test_dxf_does_not_silently_remove_nearly_coincident_vertex(tmp_path):
    points = np.array(
        [
            [0.0, 0.0],
            [10.0, 0.0],
            [10.0, 10.0],
            [0.0, 10.0],
            [5e-13, 0.0],
        ]
    )
    result = export_profile_dxf(tmp_path / "near_closed.dxf", points)
    assert result.vertex_count == 5
    assert result.readback.closed


def test_dxf_custom_layer_and_invalid_options(tmp_path, profile):
    result = export_profile_dxf(
        tmp_path / "custom.dxf",
        profile.points,
        layer="摆线轮_工作齿廓",
    )
    assert result.readback.layer == "摆线轮_工作齿廓"
    assert result.readback.measurement == 1
    with pytest.raises(ValueError, match="valid DXF layer"):
        export_profile_dxf(tmp_path / "bad_layer.dxf", profile.points, layer="A<B")
    with pytest.raises(TypeError, match="overwrite"):
        export_profile_dxf(
            tmp_path / "bad_overwrite.dxf",
            profile.points,
            overwrite=1,
        )


@pytest.mark.parametrize(
    "export_function",
    [export_coordinates_csv, export_profile_dxf],
)
def test_export_rejects_too_few_or_nonfinite_points(tmp_path, export_function):
    with pytest.raises(ValueError, match="at least 3"):
        export_function(tmp_path / "bad", [[0.0, 0.0], [1.0, 0.0]])
    with pytest.raises(ValueError, match="finite"):
        export_function(
            tmp_path / "bad2",
            [[0.0, 0.0], [1.0, 0.0], [np.nan, 1.0]],
        )
