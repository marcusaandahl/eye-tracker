"""record-session's rig step (DECISIONS 89, 95, 96): the default rig file calibration/rig.json is
the template, opened for editing before each session; --skip-rig uses it unedited."""

import json

import pytest

from et_core.rig import Rig
from et_real import record_session

RIG = Rig(scene_pivot_from_eye_pivot_mm=(29.5, -250.0, 1.684), eye_camera_tilt_deg=40.0, scene_camera_tilt_deg=0.0,
          eye_pivot_to_lens_tip_mm=(0.0, 0.0, 45.75), scene_pivot_to_lens_tip_mm=(0.0, 0.0, 45.75),
          notes="lens-holder end only")


@pytest.fixture
def no_prompts(monkeypatch):
    def refuse(*_, **__):
        raise AssertionError("--skip-rig must not open an editor or wait for input")

    monkeypatch.setattr("builtins.input", refuse)
    monkeypatch.setattr(record_session.subprocess, "run", refuse)


def test_skip_rig_copies_the_default_rig_into_the_session_without_asking(tmp_path, no_prompts):
    template = tmp_path / "calibration" / "rig.json"
    template.parent.mkdir()
    RIG.save(template)
    session = tmp_path / "session"
    session.mkdir()

    rig = record_session.prepare_rig_file(session, template=template, skip=True)

    assert rig == RIG
    assert Rig.load(session / "rig.json") == RIG


def test_skip_rig_without_a_default_rig_file_stops_with_a_clear_message(tmp_path, no_prompts):
    (tmp_path / "session").mkdir()
    with pytest.raises(SystemExit, match="no default rig file"):
        record_session.prepare_rig_file(tmp_path / "session", template=tmp_path / "missing.json", skip=True)


def test_skip_rig_with_empty_values_in_the_default_stops_with_a_clear_message(tmp_path, no_prompts):
    template = tmp_path / "rig.json"
    template.write_text(json.dumps({"scene_pivot_from_eye_pivot_mm": [None, None, None],
                                    "eye_camera_tilt_deg": None, "scene_camera_tilt_deg": None,
                                    "eye_pivot_to_lens_tip_mm": [None, None, None],
                                    "scene_pivot_to_lens_tip_mm": [None, None, None]}))
    (tmp_path / "session").mkdir()
    with pytest.raises(SystemExit, match="empty"):
        record_session.prepare_rig_file(tmp_path / "session", template=template, skip=True)
