from vert import config, main


def test_config_dir_follows_xdg(xdg):
    assert config.config_dir() == xdg / "config" / "vert"


def test_cache_dir_follows_xdg(xdg):
    assert config.cache_dir() == xdg / "cache" / "vert"


def test_version_flag(capsys):
    assert main.main(["--version"]) == 0
    assert capsys.readouterr().out.strip() == "vert 0.1.0"
