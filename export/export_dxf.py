import re
from dataclasses import dataclass
from pathlib import Path

import ezdxf
import numpy as np
from ezdxf import units


LAYER_NAME_PATTERN = re.compile(r'^[^<>/\\":;?*|=]+$')


@dataclass(frozen=True)
class DxfReadbackResult:
    unit_code: int
    measurement: int
    layer: str
    entity_count: int
    vertex_count: int
    closed: bool
    max_coordinate_error: float


@dataclass(frozen=True)
class DxfExportResult:
    path: Path
    layer: str
    vertex_count: int
    readback: DxfReadbackResult


def _validate_vertices(points):
    points_array = np.asarray(points, dtype=float)
    if points_array.ndim != 2 or points_array.shape[1] != 2:
        raise ValueError("points must have shape (N, 2)")
    if len(points_array) < 3:
        raise ValueError("at least 3 points are required")
    if not np.all(np.isfinite(points_array)):
        raise ValueError("points must be finite")
    if np.array_equal(points_array[0], points_array[-1]):
        points_array = points_array[:-1]
    if len(points_array) < 3:
        raise ValueError("at least 3 distinct closed-curve vertices are required")
    return points_array


def export_profile_dxf(
    path,
    points,
    layer: str = "CYCLOID_PROFILE",
    overwrite: bool = False,
) -> DxfExportResult:
    if (
        not isinstance(layer, str)
        or not layer
        or layer != layer.strip()
        or len(layer) > 255
        or not LAYER_NAME_PATTERN.fullmatch(layer)
    ):
        raise ValueError("layer is not a valid DXF layer name")
    if not isinstance(overwrite, bool):
        raise TypeError("overwrite must be a boolean")
    vertices = _validate_vertices(points)
    output = Path(path)
    if output.exists() and not overwrite:
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)

    document = ezdxf.new("R2010", setup=True)
    document.units = units.MM
    document.header["$MEASUREMENT"] = 1
    if layer not in document.layers:
        document.layers.add(layer, color=3)
    modelspace = document.modelspace()
    modelspace.add_lwpolyline(
        [(float(point[0]), float(point[1])) for point in vertices],
        close=True,
        dxfattribs={"layer": layer},
    )
    document.saveas(output)

    readback_document = ezdxf.readfile(output)
    readback_entities = [
        entity
        for entity in readback_document.modelspace()
        if entity.dxftype() == "LWPOLYLINE" and entity.dxf.layer == layer
    ]
    if len(readback_entities) != 1:
        raise RuntimeError("DXF readback did not find exactly one exported polyline")
    entity = readback_entities[0]
    readback_vertices = np.asarray(entity.get_points("xy"), dtype=float)
    if readback_vertices.shape != vertices.shape:
        raise RuntimeError("DXF readback vertex count does not match export")
    coordinate_error = float(
        np.max(np.linalg.norm(readback_vertices - vertices, axis=-1))
    )
    unit_code = int(readback_document.header.get("$INSUNITS", 0))
    measurement = int(readback_document.header.get("$MEASUREMENT", 0))
    closed = bool(entity.closed)
    if unit_code != units.MM or measurement != 1:
        raise RuntimeError("DXF readback unit is not millimetres")
    if not closed:
        raise RuntimeError("DXF readback polyline is not closed")
    if coordinate_error > 1e-9:
        raise RuntimeError("DXF readback coordinate error exceeds tolerance")
    return DxfExportResult(
        path=output,
        layer=layer,
        vertex_count=len(vertices),
        readback=DxfReadbackResult(
            unit_code=unit_code,
            measurement=measurement,
            layer=layer,
            entity_count=len(readback_entities),
            vertex_count=len(readback_vertices),
            closed=closed,
            max_coordinate_error=coordinate_error,
        ),
    )
