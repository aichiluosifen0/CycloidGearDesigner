import json
import math
from dataclasses import replace

import numpy as np
import pytest

from core import CycloidParameters, OutputPinParameters
from modification import ModificationParameters
import storage.project_store as project_module
from storage import (
    DesignProject,
    ProjectFormatError,
    ProjectStore,
    TransmissionSettings,
    project_from_dict,
)


def make_parameters():
    return CycloidParameters(
        Zp=40,
        Zc=39,
        Rp=50.0,
        rp=2.0,
        e=1.0,
        B=8.0,
    )


def make_output(roller_radius=6.0):
    return OutputPinParameters(
        count=8,
        distribution_radius=25.0,
        pin_radius=4.0,
        roller_radius=roller_radius,
        hole_radius=7.25,
        phase=math.radians(15.0),
    )


def make_project(store):
    return store.create_project(
        "测试方案",
        parameters=make_parameters(),
        transmission=TransmissionSettings(
            input_speed_rpm=1200.0,
            input_angle_deg=30.0,
            rated_torque_nm=350.0,
        ),
        modification=ModificationParameters(
            normal_offset=-0.05,
            radial_shift=0.1,
        ),
        output=make_output(),
        notes="开发测试",
    )


def test_project_roundtrip_and_listing(tmp_path):
    store = ProjectStore(tmp_path / "projects")
    created = make_project(store)
    path = store.root / f"{created.project_id}.json"
    assert path.is_file()

    loaded = store.load_project(created.project_id)
    assert loaded.name == "测试方案"
    assert loaded.parameters == make_parameters()
    assert loaded.transmission == TransmissionSettings(1200.0, 30.0, 350.0)
    assert loaded.modification == ModificationParameters(-0.05, 0.1)
    assert loaded.output.phase == pytest.approx(math.radians(15.0))
    assert loaded.notes == "开发测试"

    summaries = store.list_projects()
    assert len(summaries) == 1
    assert summaries[0].project_id == created.project_id
    assert summaries[0].Zp == 40
    assert summaries[0].Zc == 39
    assert summaries[0].e == 1.0

    document = json.loads(path.read_text(encoding="utf-8"))
    assert document["schema_version"] == 1
    assert document["project"]["cycloid"]["Rp"] == 50.0
    assert document["project"]["output_pin"]["phase_deg"] == pytest.approx(15.0)


def test_project_save_update_copy_and_delete(tmp_path):
    store = ProjectStore(tmp_path / "projects")
    created = make_project(store)
    updated = store.save_project(
        DesignProject(
            project_id=created.project_id,
            name="更新方案",
            created_utc=created.created_utc,
            updated_utc=created.updated_utc,
            parameters=make_parameters(),
            transmission=created.transmission,
            modification=created.modification,
            output=created.output,
            notes="已修改",
        )
    )
    assert updated.name == "更新方案"
    assert store.load_project(created.project_id).notes == "已修改"

    duplicate = store.copy_project(created.project_id, "复制方案")
    assert duplicate.project_id != created.project_id
    assert duplicate.name == "复制方案"
    assert store.load_project(duplicate.project_id).parameters == make_parameters()
    assert len(store.list_projects()) == 2

    store.delete_project(created.project_id)
    assert len(store.list_projects()) == 1
    with pytest.raises(FileNotFoundError):
        store.load_project(created.project_id)
    with pytest.raises(FileNotFoundError):
        store.delete_project(created.project_id)


def test_restore_default_project(tmp_path):
    store = ProjectStore(tmp_path / "projects")
    project = store.restore_default()
    assert project.parameters == CycloidParameters()
    assert project.parameters.e == 1.5
    assert project.name == "默认方案"
    assert store.load_project(project.project_id).parameters == CycloidParameters()


def test_null_roller_roundtrip(tmp_path):
    store = ProjectStore(tmp_path / "projects")
    project = store.create_project(
        "无滚子",
        parameters=make_parameters(),
        output=make_output(roller_radius=None),
    )
    assert store.load_project(project.project_id).output.roller_radius is None


def test_store_rejects_path_traversal_and_bad_schema(tmp_path):
    store = ProjectStore(tmp_path / "projects")
    with pytest.raises(ValueError, match="invalid project_id"):
        store.load_project("../outside")
    with pytest.raises(ProjectFormatError, match="unsupported schema_version"):
        project_from_dict({"schema_version": 99, "project": {}})

    store.root.mkdir(parents=True)
    bad_id = "a" * 32
    (store.root / f"{bad_id}.json").write_text(
        json.dumps({"schema_version": 99, "project": {}}),
        encoding="utf-8",
    )
    with pytest.raises(ProjectFormatError, match="unsupported schema_version"):
        store.load_project(bad_id)
    with pytest.raises(ProjectFormatError, match="unsupported schema_version"):
        store.list_projects()


def test_invalid_project_name_is_rejected(tmp_path):
    store = ProjectStore(tmp_path / "projects")
    with pytest.raises(ValueError, match="non-empty"):
        store.create_project("   ")


def test_numpy_integer_parameters_are_json_serializable(tmp_path):
    store = ProjectStore(tmp_path / "projects")
    parameters = CycloidParameters(
        Zp=np.int64(40),
        Zc=np.int64(39),
        Rp=50.0,
        rp=2.0,
        e=1.0,
        B=8.0,
    )
    output = OutputPinParameters(
        count=np.int64(8),
        distribution_radius=25.0,
        pin_radius=4.0,
        roller_radius=6.0,
        hole_radius=7.25,
    )
    project = store.create_project("numpy 类型", parameters=parameters, output=output)
    document = json.loads(
        (store.root / f"{project.project_id}.json").read_text(encoding="utf-8")
    )
    assert isinstance(document["project"]["cycloid"]["Zp"], int)
    assert isinstance(document["project"]["output_pin"]["count"], int)
    assert store.load_project(project.project_id).parameters == parameters


def test_atomic_write_failure_leaves_original_and_no_temporary_file(tmp_path, monkeypatch):
    store = ProjectStore(tmp_path / "projects")
    project = make_project(store)
    path = store.root / f"{project.project_id}.json"
    original = path.read_bytes()

    def fail_dump(*args, **kwargs):
        raise RuntimeError("simulated dump failure")

    monkeypatch.setattr(project_module.json, "dump", fail_dump)
    with pytest.raises(RuntimeError, match="simulated"):
        store.save_project(replace(project, name="不应保存"))
    assert path.read_bytes() == original
    assert list(store.root.glob("*.tmp")) == []
    assert list(store.root.glob(".*.tmp")) == []


def test_malformed_json_and_non_utc_timestamps_are_rejected(tmp_path):
    store = ProjectStore(tmp_path / "projects")
    store.root.mkdir(parents=True)
    bad_id = "b" * 32
    (store.root / f"{bad_id}.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(ProjectFormatError, match="invalid JSON"):
        store.load_project(bad_id)

    project = make_project(store)
    with pytest.raises(ValueError, match="timezone-aware UTC"):
        replace(project, created_utc="2026-01-01T00:00:00")
