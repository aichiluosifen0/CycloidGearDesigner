import json
import math
import os
import re
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from numbers import Integral, Real
from pathlib import Path

import numpy as np

from core import CycloidParameters, OutputPinParameters
from modification import ModificationParameters


SCHEMA_VERSION = 1
PROJECT_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")
_language = "中文"


def set_language(language) -> None:
    global _language
    _language = language


def _t(chinese, english):
    return english if _language == "English" else chinese


class ProjectFormatError(ValueError):
    pass


def _validate_utc_timestamp(value, name):
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{name} must be an ISO-8601 timestamp") from error
    if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
        raise ValueError(f"{name} must be a timezone-aware UTC timestamp")


@dataclass(frozen=True)
class TransmissionSettings:
    input_speed_rpm: float = 1500.0
    input_angle_deg: float = 0.0
    rated_torque_nm: float = 0.0

    def __post_init__(self) -> None:
        for name in ("input_speed_rpm", "input_angle_deg", "rated_torque_nm"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, Real):
                raise TypeError(f"{name} must be a real number")
            value = float(value)
            if not np.isfinite(value):
                raise ValueError(f"{name} must be finite")
            object.__setattr__(self, name, value)


@dataclass(frozen=True)
class DesignProject:
    project_id: str
    name: str
    created_utc: str
    updated_utc: str
    parameters: CycloidParameters
    transmission: TransmissionSettings
    modification: ModificationParameters
    output: OutputPinParameters
    notes: str = ""
    schema_version: int = SCHEMA_VERSION

    def __post_init__(self) -> None:
        if self.schema_version != SCHEMA_VERSION:
            raise ValueError(f"unsupported schema_version: {self.schema_version}")
        if not isinstance(self.project_id, str) or not PROJECT_ID_PATTERN.fullmatch(
            self.project_id
        ):
            raise ValueError("project_id must be a 32-character lowercase hex UUID")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("project name must be a non-empty string")
        if len(self.name) > 120:
            raise ValueError("project name must not exceed 120 characters")
        for name in ("created_utc", "updated_utc"):
            _validate_utc_timestamp(getattr(self, name), name)
        if not isinstance(self.notes, str):
            raise TypeError("notes must be a string")


@dataclass(frozen=True)
class ProjectSummary:
    project_id: str
    name: str
    updated_utc: str
    Zp: int
    Zc: int
    e: float


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _new_project_id() -> str:
    return uuid.uuid4().hex


def _require_mapping(value, name):
    if not isinstance(value, Mapping):
        raise ProjectFormatError(f"{name} must be a JSON object")
    return value


def _require_number(value, name, *, minimum=None):
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ProjectFormatError(f"{name} must be a number")
    value = float(value)
    if not np.isfinite(value):
        raise ProjectFormatError(f"{name} must be finite")
    if minimum is not None and value < minimum:
        raise ProjectFormatError(f"{name} must be at least {minimum}")
    return value


def _require_integer(value, name, *, minimum=None):
    if isinstance(value, bool) or not isinstance(value, Integral):
        raise ProjectFormatError(f"{name} must be an integer")
    value = int(value)
    if minimum is not None and value < minimum:
        raise ProjectFormatError(f"{name} must be at least {minimum}")
    return value


def _cycloid_to_dict(parameters: CycloidParameters) -> dict:
    return {
        "Zp": parameters.Zp,
        "Zc": parameters.Zc,
        "Rp": parameters.Rp,
        "rp": parameters.rp,
        "e": parameters.e,
        "B": parameters.B,
    }


def _transmission_to_dict(settings: TransmissionSettings) -> dict:
    return {
        "input_speed_rpm": settings.input_speed_rpm,
        "input_angle_deg": settings.input_angle_deg,
        "rated_torque_nm": settings.rated_torque_nm,
    }


def _modification_to_dict(modification: ModificationParameters) -> dict:
    return {
        "normal_offset": modification.normal_offset,
        "radial_shift": modification.radial_shift,
    }


def _output_to_dict(output: OutputPinParameters) -> dict:
    return {
        "count": output.count,
        "distribution_radius": output.distribution_radius,
        "pin_radius": output.pin_radius,
        "roller_radius": output.roller_radius,
        "hole_radius": output.hole_radius,
        "phase_deg": math.degrees(output.phase),
    }


def project_to_dict(project: DesignProject) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "project": {
            "id": project.project_id,
            "name": project.name,
            "created_utc": project.created_utc,
            "updated_utc": project.updated_utc,
            "notes": project.notes,
            "cycloid": _cycloid_to_dict(project.parameters),
            "transmission": _transmission_to_dict(project.transmission),
            "modification": _modification_to_dict(project.modification),
            "output_pin": _output_to_dict(project.output),
        },
    }


def project_from_dict(data) -> DesignProject:
    root = _require_mapping(data, "document")
    version = _require_integer(root.get("schema_version"), "schema_version", minimum=1)
    if version != SCHEMA_VERSION:
        raise ProjectFormatError(f"unsupported schema_version: {version}")
    project = _require_mapping(root.get("project"), "project")
    cycloid_data = _require_mapping(project.get("cycloid"), "cycloid")
    transmission_data = _require_mapping(
        project.get("transmission"), "transmission"
    )
    modification_data = _require_mapping(
        project.get("modification"), "modification"
    )
    output_data = _require_mapping(project.get("output_pin"), "output_pin")

    try:
        parameters = CycloidParameters(
            Zp=_require_integer(cycloid_data.get("Zp"), "Zp", minimum=3),
            Zc=_require_integer(cycloid_data.get("Zc"), "Zc", minimum=3),
            Rp=_require_number(cycloid_data.get("Rp"), "Rp", minimum=0.0),
            rp=_require_number(cycloid_data.get("rp"), "rp", minimum=0.0),
            e=_require_number(cycloid_data.get("e"), "e", minimum=0.0),
            B=_require_number(cycloid_data.get("B"), "B", minimum=0.0),
        )
        transmission = TransmissionSettings(
            input_speed_rpm=_require_number(
                transmission_data.get("input_speed_rpm"), "input_speed_rpm"
            ),
            input_angle_deg=_require_number(
                transmission_data.get("input_angle_deg"), "input_angle_deg"
            ),
            rated_torque_nm=_require_number(
                transmission_data.get("rated_torque_nm"), "rated_torque_nm"
            ),
        )
        modification = ModificationParameters(
            normal_offset=_require_number(
                modification_data.get("normal_offset"), "normal_offset"
            ),
            radial_shift=_require_number(
                modification_data.get("radial_shift"), "radial_shift"
            ),
        )
        roller_radius = output_data.get("roller_radius")
        if roller_radius is not None:
            roller_radius = _require_number(roller_radius, "roller_radius", minimum=0.0)
        output = OutputPinParameters(
            count=_require_integer(output_data.get("count"), "count", minimum=1),
            distribution_radius=_require_number(
                output_data.get("distribution_radius"),
                "distribution_radius",
                minimum=0.0,
            ),
            pin_radius=_require_number(
                output_data.get("pin_radius"), "pin_radius", minimum=0.0
            ),
            roller_radius=roller_radius,
            hole_radius=_require_number(
                output_data.get("hole_radius"), "hole_radius", minimum=0.0
            ),
            phase=math.radians(
                _require_number(output_data.get("phase_deg"), "phase_deg")
            ),
        )
        return DesignProject(
            project_id=project.get("id"),
            name=project.get("name"),
            created_utc=project.get("created_utc"),
            updated_utc=project.get("updated_utc"),
            parameters=parameters,
            transmission=transmission,
            modification=modification,
            output=output,
            notes=project.get("notes", ""),
            schema_version=version,
        )
    except (TypeError, ValueError) as error:
        if isinstance(error, ProjectFormatError):
            raise
        raise ProjectFormatError(str(error)) from error


class ProjectStore:
    def __init__(self, root: str | Path | None = None) -> None:
        self.root = (
            Path(root)
            if root is not None
            else Path(__file__).resolve().parent.parent / "data" / "projects"
        )

    def _path_for(self, project_id: str) -> Path:
        if not isinstance(project_id, str) or not PROJECT_ID_PATTERN.fullmatch(
            project_id
        ):
            raise ValueError("invalid project_id")
        return self.root / f"{project_id}.json"

    def create_project(
        self,
        name: str,
        parameters: CycloidParameters | None = None,
        transmission: TransmissionSettings | None = None,
        modification: ModificationParameters | None = None,
        output: OutputPinParameters | None = None,
        notes: str = "",
    ) -> DesignProject:
        now = _utc_now()
        project = DesignProject(
            project_id=_new_project_id(),
            name=name,
            created_utc=now,
            updated_utc=now,
            parameters=parameters or CycloidParameters(),
            transmission=transmission or TransmissionSettings(),
            modification=modification or ModificationParameters(),
            output=output
            or OutputPinParameters(
                count=8,
                distribution_radius=25.0,
                pin_radius=4.0,
                roller_radius=6.0,
                hole_radius=7.75,
            ),
            notes=notes,
        )
        return self.save_project(project)

    def save_project(self, project: DesignProject) -> DesignProject:
        if not isinstance(project, DesignProject):
            raise TypeError("project must be a DesignProject")
        updated = replace(project, updated_utc=_utc_now())
        path = self._path_for(updated.project_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
        try:
            with temporary.open("w", encoding="utf-8", newline="\n") as handle:
                json.dump(
                    project_to_dict(updated),
                    handle,
                    ensure_ascii=False,
                    indent=2,
                )
                handle.write("\n")
            os.replace(temporary, path)
        finally:
            if temporary.exists():
                try:
                    temporary.unlink()
                except OSError:
                    pass
        return updated

    def load_project(self, project_id: str) -> DesignProject:
        path = self._path_for(project_id)
        if not path.is_file():
            raise FileNotFoundError(path)
        try:
            with path.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
            project = project_from_dict(data)
        except json.JSONDecodeError as error:
            raise ProjectFormatError(f"invalid JSON: {path.name}") from error
        if project.project_id != project_id:
            raise ProjectFormatError("stored project id does not match filename")
        return project

    def list_projects(self) -> list[ProjectSummary]:
        if not self.root.exists():
            return []
        summaries = []
        for path in sorted(self.root.glob("*.json")):
            project_id = path.stem
            if not PROJECT_ID_PATTERN.fullmatch(project_id):
                continue
            project = self.load_project(project_id)
            summaries.append(
                ProjectSummary(
                    project_id=project.project_id,
                    name=project.name,
                    updated_utc=project.updated_utc,
                    Zp=project.parameters.Zp,
                    Zc=project.parameters.Zc,
                    e=project.parameters.e,
                )
            )
        return sorted(
            summaries,
            key=lambda item: (
                datetime.fromisoformat(item.updated_utc),
                item.project_id,
            ),
            reverse=True,
        )

    def copy_project(self, project_id: str, new_name: str | None = None) -> DesignProject:
        source = self.load_project(project_id)
        if new_name is None:
            duplicate_name = source.name + _t(" 副本", " (copy)")
        elif isinstance(new_name, str):
            duplicate_name = new_name
        else:
            raise TypeError("new_name must be a string or None")
        now = _utc_now()
        duplicate = replace(
            source,
            project_id=_new_project_id(),
            name=duplicate_name,
            created_utc=now,
            updated_utc=now,
        )
        return self.save_project(duplicate)

    def delete_project(self, project_id: str) -> None:
        path = self._path_for(project_id)
        if not path.is_file():
            raise FileNotFoundError(path)
        path.unlink()

    def restore_default(self, name: str | None = None) -> DesignProject:
        return self.create_project(
            name=name if name is not None else _t("默认方案", "Default design"),
            parameters=CycloidParameters(),
            transmission=TransmissionSettings(),
            modification=ModificationParameters(),
            output=OutputPinParameters(
                count=8,
                distribution_radius=25.0,
                pin_radius=4.0,
                roller_radius=6.0,
                hole_radius=7.75,
            ),
            notes=_t(
                "恢复默认参数；默认参数仅用于演示和算法测试。",
                "Default parameters restored; default parameters are for demonstration and algorithm testing only.",
            ),
        )
