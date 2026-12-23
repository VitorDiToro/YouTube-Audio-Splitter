import sys
from types import SimpleNamespace

import pytest

import youtube_audio_splitter as yas


@pytest.fixture
def fakes(monkeypatch, tmp_path):
    """Replace download_audio and split_audio with recorders."""
    state = SimpleNamespace(download_calls=[], split_calls=[], download_error=None)
    temp_file = tmp_path / "audio_temp.mp3"

    def fake_download(*args, **kwargs):
        state.download_calls.append((args, kwargs))
        if state.download_error is not None:
            raise state.download_error
        temp_file.write_bytes(b"fake mp3")
        return str(temp_file), "Video"

    def fake_split(*args, **kwargs):
        state.split_calls.append((args, kwargs))

    monkeypatch.setattr(yas, "download_audio", fake_download)
    monkeypatch.setattr(yas, "split_audio", fake_split)
    state.temp_file = temp_file
    return state


@pytest.fixture
def run(monkeypatch):
    def _run(*argv: str) -> None:
        monkeypatch.setattr(sys, "argv", ["prog", *argv])
        yas.main()

    return _run


@pytest.fixture
def tracklist(write_tracklist) -> str:
    return str(write_tracklist("0:00 - A\n1:00 - B\n"))


def test_invalid_tracklist_exits_before_download(fakes, run, write_tracklist, capsys):
    path = write_tracklist("# only comments\n")

    with pytest.raises(SystemExit) as excinfo:
        run("u", str(path))

    assert excinfo.value.code == 1
    assert fakes.download_calls == []
    assert "Error" in capsys.readouterr().err


def test_removes_temp_file_by_default(fakes, run, tracklist):
    run("u", tracklist)

    assert not fakes.temp_file.exists()


def test_keep_original_flag(fakes, run, tracklist):
    run("u", tracklist, "-k")

    assert fakes.temp_file.exists()


def test_quality_is_forwarded(fakes, run, tracklist):
    run("u", tracklist, "-q", "192")

    assert fakes.download_calls[0][1]["quality"] == "192"
    assert fakes.split_calls[0][1]["bitrate"] == "192k"


def test_download_failure_exits_1(fakes, run, tracklist, capsys):
    fakes.download_error = RuntimeError("boom")

    with pytest.raises(SystemExit) as excinfo:
        run("u", tracklist)

    assert excinfo.value.code == 1
    assert "boom" in capsys.readouterr().err


@pytest.mark.xfail(
    reason="bug conhecido: 1:23:45 é exibido como 83:45", strict=True, raises=AssertionError
)
def test_lists_hour_long_timestamps(fakes, run, write_tracklist, capsys):
    path = write_tracklist("1:23:45 - Long\n")

    run("u", str(path))

    assert "1:23:45 - Long" in capsys.readouterr().out
