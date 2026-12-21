import numpy as np

from ui.components import _plate_mesh


def test_plate_mesh_has_open_holes_and_correct_surface_area():
    angles = np.linspace(0.0, 2.0 * np.pi, 64, endpoint=False)
    boundary = 10.0 * np.column_stack((np.cos(angles), np.sin(angles)))
    hole_center = np.array([[1.0, -0.5]])
    thickness = 2.0
    vertices, faces, mesh_boundary = _plate_mesh(
        boundary,
        thickness,
        hole_center,
        3.0,
        boundary_points=64,
        hole_segments=64,
    )
    triangles = vertices[faces]
    surface_area = float(
        np.sum(
            0.5
            * np.linalg.norm(
                np.cross(
                    triangles[:, 1] - triangles[:, 0],
                    triangles[:, 2] - triangles[:, 0],
                ),
                axis=1,
            )
        )
    )

    def polygon_area(points):
        return 0.5 * abs(
            float(
                np.sum(
                    points[:, 0] * np.roll(points[:, 1], -1)
                    - points[:, 1] * np.roll(points[:, 0], -1)
                )
            )
        )

    hole_ring = vertices[len(mesh_boundary) : len(mesh_boundary) + 64, :2]
    expected_area = (
        2.0 * (polygon_area(mesh_boundary) - polygon_area(hole_ring))
        + thickness
        * (
            np.linalg.norm(np.roll(mesh_boundary, -1, axis=0) - mesh_boundary, axis=1).sum()
            + np.linalg.norm(np.roll(hole_ring, -1, axis=0) - hole_ring, axis=1).sum()
        )
    )
    np.testing.assert_allclose(surface_area, expected_area, rtol=1e-10)
