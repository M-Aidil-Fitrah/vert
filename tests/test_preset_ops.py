import pytest

from vert import preset_ops as ops
from vert import presets


@pytest.fixture
def cfg():
    return presets.load_defaults()


def _get(cfg, pid):
    return next(p for p in cfg.presets if p.id == pid)


def test_group_of():
    assert ops.group_of(_get(presets.load_defaults(), "to-mp3")) == "audio"
    assert ops.group_of(_get(presets.load_defaults(), "office-to-pdf")) == "documents"
    assert ops.group_of(_get(presets.load_defaults(), "pdf-to-png")) == "documents"


def test_grouped_keeps_order(cfg):
    groups = ops.grouped(cfg)
    assert list(groups) == ["audio", "video", "image", "documents", "files"]
    assert [p.id for p in groups["audio"]][:2] == ["to-mp3", "to-aac"]


def test_apply_bitrate(cfg):
    p = ops.apply_field(_get(cfg, "to-mp3"), "option:audio_bitrate", "320k")
    assert p.options["audio_bitrate"] == "320k"
    assert _get(cfg, "to-mp3").options["audio_bitrate"] == "192k"  # original untouched


def test_invalid_template_raises(cfg):
    with pytest.raises(presets.PresetError):
        ops.apply_field(_get(cfg, "to-mp3"), "filename", "{nama}.{ext}")


def test_last_input_cannot_be_removed(cfg):
    p = ops.apply_field(_get(cfg, "to-mp3"), "inputs", ["audio"])
    with pytest.raises(presets.PresetError):
        ops.apply_field(p, "inputs", [])


def test_move_requires_folder(cfg):
    with pytest.raises(presets.PresetError):
        ops.apply_field(_get(cfg, "to-mp3"), "after_action", "move")
    p = ops.apply_field(_get(cfg, "to-mp3"), "move_to", "/tmp/done")
    assert ops.apply_field(p, "after_action", "move").after.action == "move"


def test_unknown_field_raises(cfg):
    with pytest.raises(presets.PresetError):
        ops.apply_field(_get(cfg, "to-mp3"), "colour", "red")


def test_replace(cfg):
    p = ops.apply_field(_get(cfg, "to-mp3"), "name", "Podcast")
    ops.replace(cfg, p)
    assert _get(cfg, "to-mp3").name == "Podcast"


def test_duplicate_inserts_after(cfg):
    new = ops.duplicate(cfg, "to-mp3")
    ids = [p.id for p in cfg.presets]
    assert ids[ids.index("to-mp3") + 1] == new.id == "to-mp3-copy"
    assert ops.duplicate(cfg, "to-mp3").id == "to-mp3-copy-2"


def test_delete(cfg):
    ops.delete(cfg, "to-ogg")
    assert "to-ogg" not in [p.id for p in cfg.presets]


def test_reset_restores_default(cfg):
    ops.replace(cfg, ops.apply_field(_get(cfg, "to-mp3"), "name", "X"))
    ops.reset(cfg, "to-mp3")
    assert _get(cfg, "to-mp3").name == _get(presets.load_defaults(), "to-mp3").name


def test_reset_custom_is_noop(cfg):
    new = ops.duplicate(cfg, "to-mp3")
    assert ops.reset(cfg, new.id) is False


def test_move_within_group(cfg):
    ops.move(cfg, "to-aac", -1)
    audio = [p.id for p in ops.grouped(cfg)["audio"]]
    assert audio[:2] == ["to-aac", "to-mp3"]
    ops.move(cfg, "to-aac", -1)  # already first: no change
    assert [p.id for p in ops.grouped(cfg)["audio"]][:2] == ["to-aac", "to-mp3"]


def test_new_preset_in_group(cfg):
    p = ops.new_preset(cfg, "image")
    assert p.inputs == ["image"] and p.backend == "image" and p in cfg.presets
    assert ops.group_of(p) == "image"


def test_describe_joins_kinds():
    from vert.ui.preset_editor import describe
    assert describe(_get(presets.load_defaults(), "to-mp3")) == \
        "Converts audio and video files to MP3."
    assert describe(_get(presets.load_defaults(), "shrink-50")) == \
        "Works on image files and keeps their format."


def test_text_kinds_group_as_documents():
    p = presets.parse({"version": 1, "settings": {}, "presets": [
        {"id": "m", "name": "M", "inputs": ["markdown"], "backend": "pandoc", "output": "html"}]}
    ).presets[0]
    assert ops.group_of(p) == "documents"


def test_export_import_roundtrip_never_overwrites(cfg):
    text = ops.export_presets(cfg)
    assert '"presets"' in text
    before = [p.id for p in cfg.presets]
    added = ops.import_presets(cfg, text)
    assert len(added) == len(before)
    assert all(a.endswith("-imported") or "-imported-" in a for a in added)
    assert [p.id for p in cfg.presets][:len(before)] == before


def test_import_new_ids_kept(cfg):
    other = presets.parse({"version": 1, "settings": {}, "presets": [
        {"id": "teman-mp3", "name": "Teman MP3", "inputs": ["audio"], "backend": "ffmpeg",
         "output": "mp3"}]})
    added = ops.import_presets(cfg, ops.export_presets(other))
    assert added == ["teman-mp3"]


def test_import_rejects_invalid(cfg):
    with pytest.raises(presets.PresetError):
        ops.import_presets(cfg, '{"version": 1, "presets": [{"id": "x"}]}')
    with pytest.raises(presets.PresetError):
        ops.import_presets(cfg, "not json")


def test_apply_favorite(cfg):
    p = ops.apply_field(_get(cfg, "to-mp3"), "favorite", True)
    assert p.favorite is True
