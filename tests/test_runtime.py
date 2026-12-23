import pytest

import youtube_audio_splitter as yas


@pytest.fixture
def environment(monkeypatch):
    """Configure what find_spec and shutil.which report."""

    def _configure(*, ejs: bool, executables: dict[str, str]) -> None:
        monkeypatch.setattr(yas, "find_spec", lambda name: object() if ejs else None)
        monkeypatch.setattr(yas.shutil, "which", lambda name: executables.get(name))

    return _configure


def test_missing_ejs_raises(environment):
    environment(ejs=False, executables={"deno": "/bin/deno", "node": "/bin/node"})

    with pytest.raises(RuntimeError, match=r"yt-dlp\[default\]"):
        yas.youtube_runtime_options()


def test_no_runtime_raises(environment):
    environment(ejs=True, executables={})

    with pytest.raises(RuntimeError, match="Deno"):
        yas.youtube_runtime_options()


def test_node_only(environment):
    environment(ejs=True, executables={"node": "/bin/node"})

    assert yas.youtube_runtime_options() == {"js_runtimes": {"node": {"path": "/bin/node"}}}


def test_deno_and_node(environment):
    environment(ejs=True, executables={"deno": "/bin/deno", "node": "/bin/node"})

    assert set(yas.youtube_runtime_options()["js_runtimes"]) == {"deno", "node"}
