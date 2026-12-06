"""End to end: every default preset converts a real sample file via `vert convert`."""
import shutil
import subprocess
from pathlib import Path

import pytest

from conftest import h264_args
from vert import deps, main, presets


def _run(argv, cwd=None):
    subprocess.run(argv, check=True, capture_output=True, cwd=cwd)


def _sample(category: str, folder: Path) -> Path:
    if category in ("audio", "video"):
        if category == "audio":
            path = folder / "rekaman rapat.wav"
            _run(["ffmpeg", "-nostdin", "-y", "-f", "lavfi", "-i", "sine=d=1", str(path)])
        else:
            path = folder / "liburan.mp4"
            _run(["ffmpeg", "-nostdin", "-y", "-f", "lavfi", "-i",
                  "testsrc=duration=1:size=320x240:rate=10", "-f", "lavfi", "-i", "sine=d=1",
                  "-shortest", *h264_args(), "-c:a", "aac", str(path)])
        return path
    if category == "any":
        album = folder / "Album Liburan"
        album.mkdir()
        (album / "a.txt").write_text("a")
        return album
    if category == "archive":
        album = folder / "arsip"
        album.mkdir()
        (album / "a.txt").write_text("a")
        _run(["zip", "-r", "-q", str(folder / "arsip.zip"), "arsip"], cwd=folder)
        shutil.rmtree(album)
        return folder / "arsip.zip"
    if category == "csv":
        path = folder / "data.csv"
        path.write_text("nama,nilai\nVert,1\n")
        return path
    if category == "markdown":
        path = folder / "catatan.md"
        path.write_text("# Judul\n\nHalo **Vert**.\n\n- satu\n- dua\n")
        return path
    if category == "text":
        path = folder / "catatan.txt"
        path.write_text("Halo dari Vert\nbaris kedua\n")
        return path
    if category == "image":
        path = folder / "foto é.png"
        tmp = folder / "plain.png"
        _run(["magick", "-size", "120x80", "xc:#2e9a70", str(tmp)])
        return tmp.rename(path)
    if category == "pdf":
        path = folder / "buku.pdf"
        tmp = folder / "p.png"
        _run(["magick", "-size", "60x80", "xc:white", str(tmp)])
        _run(["magick", str(tmp), str(tmp), str(path)])
        tmp.unlink()
        return path
    if category == "office":
        txt = folder / "surat.txt"
        txt.write_text("Halo dari Vert\n")
        profile = f"-env:UserInstallation=file://{folder}/lo"
        _run(["soffice", profile, "--headless", "--convert-to", "odt", "--outdir", str(folder),
              str(txt)])
        txt.unlink()
        return folder / "surat.odt"
    raise ValueError(category)


def _kind(path: Path) -> str:
    out = subprocess.run(["file", "-b", "--mime-type", str(path)], capture_output=True,
                         text=True, check=True)
    return out.stdout.strip()


EXPECTED_MIME = {
    "mp3": "audio/mpeg", "m4a": "audio/x-m4a", "ogg": "audio/ogg", "flac": "audio/flac",
    "wav": "audio/x-wav", "mp4": "video/mp4", "webm": "video/webm", "mkv": "video/x-matroska",
    "gif": "image/gif", "jpg": "image/jpeg", "png": "image/png", "webp": "image/webp",
    "ico": "image/vnd.microsoft.icon", "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "html": "text/html", "txt": "text/plain", "zip": "application/zip", "csv": "text/csv",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "avif": "image/avif", "odt": "application/vnd.oasis.opendocument.text",
}


@pytest.mark.parametrize("preset", presets.load_defaults().presets, ids=lambda p: p.id)
def test_preset_converts_real_file(preset, tmp_path, xdg, capsys, monkeypatch):
    ok, reason = deps.preset_available(preset, deps.check())
    if not ok:
        pytest.skip(reason)
    folder = tmp_path / "files"
    folder.mkdir()
    src = _sample(preset.inputs[0], folder)
    if preset.extensions:
        target = preset.extensions[0]
        converted = src.with_suffix(target)
        if target == ".svg":
            converted.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="40" '
                                 'height="30"><rect width="40" height="30" fill="#2e9a70"/></svg>')
        elif target in (".xlsx", ".xls", ".ods"):
            csv = folder / "tabel.csv"
            csv.write_text("nama,nilai\nVert,1\n")
            _run(["soffice", f"-env:UserInstallation=file://{folder}/lo", "--headless",
                  "--convert-to", target.lstrip("."), "--outdir", str(folder), str(csv)])
            converted = folder / f"tabel{target}"
        else:
            _run(["magick", str(src), str(converted)])
        if src.exists() and src != converted:
            src.unlink() if src.is_file() else shutil.rmtree(src)
        src = converted
    sources = [src]
    for n in range(1, preset.min_files):
        extra = folder / f"extra{n}{src.suffix}"
        shutil.copy(src, extra)
        sources.append(extra)
    cfg, _w = presets.load()
    for p in cfg.presets:
        p.enabled = True
    presets.save(cfg)

    argv = ["convert", "--preset", preset.id, "--no-ui"]
    if main.needs_password(preset):
        import io
        monkeypatch.setattr("sys.stdin", io.StringIO("rahasia\n"))
        argv.append("--password-stdin")
    code = main.main([*argv, *map(str, sources)])
    captured = capsys.readouterr()
    assert code == 0, captured.err
    outputs = [Path(line[6:]) for line in captured.out.splitlines() if line.startswith("done: ")]
    assert outputs and all(o.exists() and o.stat().st_size > 0 for o in outputs)
    if preset.output == "extract":
        assert all(o.is_dir() and any(o.iterdir()) for o in outputs)
    else:
        ext = src.suffix.lstrip(".") if preset.output == "same" else preset.output
        for out in outputs:
            assert out.suffix == "." + ext
            assert _kind(out) in (EXPECTED_MIME[ext], "audio/wav", "image/x-icon", "text/plain")
    assert all(s.exists() for s in sources)
    assert not [p for p in folder.iterdir() if ".vert-tmp" in p.name]
