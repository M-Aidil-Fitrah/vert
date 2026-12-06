from vert import config, main


def test_config_dir_follows_xdg(xdg):
    assert config.config_dir() == xdg / "config" / "vert"


def test_cache_dir_follows_xdg(xdg):
    assert config.cache_dir() == xdg / "cache" / "vert"


def test_version_flag(capsys):
    assert main.main(["--version"]) == 0
    assert capsys.readouterr().out.strip() == "vert 0.5.0"


def test_vert_command_from_source_runs_main(tmp_path):
    import subprocess
    out = subprocess.run(config.vert_command() + ["--version"], capture_output=True, text=True)
    assert out.stdout.strip() == "vert 0.5.0"
