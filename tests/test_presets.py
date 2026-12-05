import json

import pytest

from vert import presets


def _raw_preset(**over):
    data = {
        "id": "x", "name": "X", "short": "X", "hint": "", "enabled": True,
        "inputs": ["audio"], "backend": "ffmpeg", "output": "mp3", "options": {},
        "filename": "{name}.{ext}", "output_dir": None,
        "after": {"action": "keep", "move_to": None},
    }
    data.update(over)
    return data


def _raw_config(*items, version=1):
    return {"version": version, "settings": {"max_jobs": 0, "notify_on_finish": True},
            "presets": list(items)}


def test_defaults_parse_and_roundtrip():
    cfg = presets.load_defaults()
    assert cfg.presets
    assert presets.parse(presets.to_dict(cfg)) == cfg


def test_default_ids_are_unique():
    ids = [p.id for p in presets.load_defaults().presets]
    assert len(ids) == len(set(ids))


def test_load_creates_file_from_defaults(xdg):
    cfg, warn = presets.load()
    assert warn is None
    assert presets.config_path().exists()
    assert cfg == presets.load_defaults()


def test_load_reads_existing_file(xdg):
    p = presets.config_path()
    p.parent.mkdir(parents=True)
    data = _raw_config(_raw_preset(id="mine"))
    data["settings"]["known_defaults"] = [x.id for x in presets.load_defaults().presets]
    p.write_text(json.dumps(data))
    cfg, warn = presets.load()
    assert warn is None
    assert [x.id for x in cfg.presets] == ["mine"]


def test_corrupt_file_is_backed_up(xdg):
    p = presets.config_path()
    p.parent.mkdir(parents=True)
    p.write_text("{nope")
    cfg, warn = presets.load()
    assert warn
    assert list(p.parent.glob("presets.json.bak-*"))
    assert cfg == presets.load_defaults()
    assert json.loads(p.read_text())["version"] == presets.SCHEMA_VERSION


def test_future_version_is_backed_up(xdg):
    p = presets.config_path()
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps(_raw_config(_raw_preset(), version=99)))
    cfg, warn = presets.load()
    assert warn
    assert list(p.parent.glob("presets.json.bak-*"))
    assert cfg == presets.load_defaults()


@pytest.mark.parametrize("bad", [
    {"backend": "nope"},
    {"inputs": []},
    {"inputs": ["spreadsheet"]},
    {"after": {"action": "delete", "move_to": None}},
    {"after": {"action": "move", "move_to": None}},
    {"id": ""},
])
def test_invalid_presets_rejected(bad):
    with pytest.raises(presets.PresetError):
        presets.parse(_raw_config(_raw_preset(**bad)))


def test_duplicate_ids_rejected():
    with pytest.raises(presets.PresetError):
        presets.parse(_raw_config(_raw_preset(id="a"), _raw_preset(id="a")))


def test_save_is_atomic(xdg, monkeypatch):
    cfg, _ = presets.load()
    p = presets.config_path()
    before = p.read_text()

    def boom(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(presets.json, "dump", boom)
    with pytest.raises(OSError):
        presets.save(cfg)
    assert p.read_text() == before
    assert not list(p.parent.glob("*.tmp"))


def test_save_then_load_roundtrip(xdg):
    cfg = presets.load_defaults()
    cfg.presets[0].name = "Renamed"
    presets.save(cfg)
    loaded, warn = presets.load()
    assert warn is None
    assert loaded.presets[0].name == "Renamed"


def test_matching_requires_all_categories():
    cfg = presets.load_defaults()
    ids = [p.id for p in presets.matching_presets(cfg, {"audio", "video"})]
    assert "to-mp3" in ids
    assert "to-mp4" not in ids
    assert [p.id for p in presets.matching_presets(cfg, {"image", "video"})] == ["compress-zip"]


def test_matching_skips_disabled_and_keeps_order():
    cfg = presets.load_defaults()
    audio = presets.matching_presets(cfg, {"audio"})
    ids = [p.id for p in audio]
    assert "to-wav" not in ids
    order = [p.id for p in cfg.presets if p.id in ids]
    assert ids == order


def test_matching_empty_selection_returns_nothing():
    assert presets.matching_presets(presets.load_defaults(), set()) == []


@pytest.mark.parametrize("bad", [
    {"after": "trash"},
    {"options": ["x"]},
    {"inputs": "audio"},
])
def test_structurally_wrong_preset_rejected(bad):
    with pytest.raises(presets.PresetError):
        presets.parse(_raw_config(_raw_preset(**bad)))


def test_structurally_wrong_file_is_backed_up(xdg):
    p = presets.config_path()
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps(_raw_config(_raw_preset(after="trash"))))
    cfg, warn = presets.load()
    assert warn and cfg.presets


def test_settings_must_be_an_object():
    data = _raw_config(_raw_preset())
    data["settings"] = "fast"
    with pytest.raises(presets.PresetError):
        presets.parse(data)


def test_restore_warning_survives_until_settings_reads_it(xdg):
    p = presets.config_path()
    p.parent.mkdir(parents=True)
    p.write_text("{nope")
    presets.load()                       # e.g. done by the Files extension
    again, warn = presets.load()         # file is valid now
    assert warn is None
    pending = presets.pop_restore_warning()
    assert pending and "restored" in pending
    assert presets.pop_restore_warning() is None


def test_min_files_and_extensions_parse():
    cfg = presets.parse(_raw_config(_raw_preset(min_files=2, extensions=[".WebP"])))
    assert cfg.presets[0].min_files == 2
    assert cfg.presets[0].extensions == [".webp"]


@pytest.mark.parametrize("bad", [{"min_files": 0}, {"min_files": "2"}, {"extensions": "webp"},
                                 {"extensions": ["webp"]}])
def test_bad_min_files_or_extensions_rejected(bad):
    with pytest.raises(presets.PresetError):
        presets.parse(_raw_config(_raw_preset(**bad)))


def test_matching_respects_min_files():
    cfg = presets.parse(_raw_config(_raw_preset(id="merge", inputs=["pdf"], min_files=2)))
    assert presets.matching_presets(cfg, {"pdf"}, n_files=1) == []
    assert [p.id for p in presets.matching_presets(cfg, {"pdf"}, n_files=2)] == ["merge"]


def test_matching_respects_extensions():
    cfg = presets.parse(_raw_config(_raw_preset(id="w", inputs=["image"], extensions=[".webp"])))
    assert presets.matching_presets(cfg, {"image"}, suffixes={".png"}) == []
    assert presets.matching_presets(cfg, {"image"}, suffixes={".webp"})
    assert presets.matching_presets(cfg, {"image"}, suffixes={".webp", ".png"}) == []


def test_specific_extension_preset_hides_builtin_twin():
    cfg = presets.load_defaults()
    webp = [p.id for p in presets.matching_presets(cfg, {"image"}, suffixes={".webp"})]
    assert "webp-to-jpg" in webp and "to-jpg" not in webp
    png = [p.id for p in presets.matching_presets(cfg, {"image"}, suffixes={".png"})]
    assert "to-jpg" in png and "webp-to-jpg" not in png


def test_v02_default_presets_exist():
    ids = {p.id for p in presets.load_defaults().presets}
    assert {"md-to-pdf", "md-to-html", "md-to-docx", "txt-to-pdf", "txt-to-docx", "merge-pdf",
            "compress-pdf", "pdf-to-text", "whatsapp-video", "remove-audio", "normalize-audio",
            "webp-to-jpg", "webp-to-png"} <= ids
    merge = next(p for p in presets.load_defaults().presets if p.id == "merge-pdf")
    assert merge.min_files == 2


def test_same_format_builtin_conversion_is_hidden():
    cfg = presets.load_defaults()
    webp = [p.id for p in presets.matching_presets(cfg, {"image"}, suffixes={".webp"})]
    assert "to-webp" not in webp
    mixed = [p.id for p in presets.matching_presets(cfg, {"image"},
                                                    suffixes={".webp", ".jpg"})]
    assert "to-webp" in mixed
    pdf = [p.id for p in presets.matching_presets(cfg, {"pdf"}, suffixes={".pdf"})]
    assert "compress-pdf" in pdf  # same format on purpose: custom file name


def test_any_input_matches_everything():
    cfg = presets.parse(_raw_config(_raw_preset(id="zip", inputs=["any"], backend="archive",
                                                output="zip")))
    for cats in ({"audio"}, {"folder", "other"}, {"image", "pdf"}):
        assert [p.id for p in presets.matching_presets(cfg, cats)] == ["zip"]


def test_favorites_come_first():
    cfg = presets.parse(_raw_config(_raw_preset(id="a"), _raw_preset(id="b", favorite=True)))
    assert [p.id for p in presets.matching_presets(cfg, {"audio"})] == ["b", "a"]


def test_same_format_rule_spares_tools():
    cfg = presets.load_defaults()
    pdf = [p.id for p in presets.matching_presets(cfg, {"pdf"}, suffixes={".pdf"})]
    assert "split-pdf" in pdf


def _old_file(ids):
    cfg = presets.load_defaults()
    data = presets.to_dict(cfg)
    data["presets"] = [p for p in data["presets"] if p["id"] in ids]
    data["settings"].pop("known_defaults", None)
    return data


def test_new_defaults_reach_an_existing_file(xdg):
    p = presets.config_path()
    p.parent.mkdir(parents=True)
    data = _old_file({"to-mp3", "to-png"})
    data["presets"][0]["name"] = "Mine"
    p.write_text(json.dumps(data))
    cfg, warn = presets.load()
    ids = [x.id for x in cfg.presets]
    assert warn is None
    assert "compress-zip" in ids and "merge-pdf" in ids
    assert next(x for x in cfg.presets if x.id == "to-mp3").name == "Mine"
    # saved, so the next load is stable
    again, _w = presets.load()
    assert [x.id for x in again.presets] == ids


def test_deleted_default_stays_deleted(xdg):
    cfg, _w = presets.load()
    cfg.presets = [x for x in cfg.presets if x.id != "to-gif"]
    presets.save(cfg)
    reloaded, _w = presets.load()
    assert "to-gif" not in [x.id for x in reloaded.presets]


def test_new_defaults_join_their_group(xdg):
    p = presets.config_path()
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps(_old_file({"to-mp3", "to-aac", "to-png"})))
    cfg, _w = presets.load()
    ids = [x.id for x in cfg.presets]
    # a later audio built-in joins the audio group, before the image presets
    assert ids.index("normalize-audio") < ids.index("to-png")



def test_upgrade_from_v03_does_not_resurrect_deleted_builtin(xdg):
    from vert.presets import RELEASE_DEFAULTS
    v03 = set(RELEASE_DEFAULTS[-1])
    p = presets.config_path()
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps(_old_file(v03 - {"to-gif"})))  # a 0.3 user deleted To GIF
    cfg, _w = presets.load()
    assert "to-gif" not in [x.id for x in cfg.presets]


def test_upgrade_from_v01_gets_later_builtins_but_not_deleted_v01_ones(xdg):
    from vert.presets import RELEASE_DEFAULTS
    v01 = set(RELEASE_DEFAULTS[0])
    p = presets.config_path()
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps(_old_file(v01 - {"to-wav"})))
    ids = [x.id for x in presets.load()[0].presets]
    assert "compress-zip" in ids and "merge-pdf" in ids and "to-wav" not in ids
