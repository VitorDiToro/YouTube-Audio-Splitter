import io
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

import youtube_audio_splitter as yas


@pytest.fixture
def fakes(monkeypatch, tmp_path):
    """Replace download_audio and split_audio with recorders."""
    state = SimpleNamespace(
        download_calls=[], split_calls=[], download_error=None, split_error=None, missing=0
    )
    out = tmp_path / "output"

    def fake_download(*args, **kwargs):
        state.download_calls.append((args, kwargs))
        if state.download_error is not None:
            raise state.download_error
        temp_file = Path(kwargs["output_path"] + ".webm")
        temp_file.write_bytes(b"fake webm")
        return str(temp_file), "Video"

    def fake_split(*args, **kwargs):
        state.split_calls.append((args, kwargs))
        if state.split_error is not None:
            raise state.split_error
        return state.missing

    monkeypatch.setattr(yas, "download_audio", fake_download)
    monkeypatch.setattr(yas, "split_audio", fake_split)
    state.temp_file = out / "audio_temp.webm"
    state.original = out / "Video (original).webm"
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


def test_removes_audio_when_all_tracks_are_saved(fakes, run, tracklist, capsys):
    run("u", tracklist)

    assert not fakes.temp_file.exists()
    assert not fakes.original.exists()
    assert "All done" in capsys.readouterr().out


def test_keep_original_flag(fakes, run, tracklist, capsys):
    run("u", tracklist, "-k")

    assert not fakes.temp_file.exists()
    assert fakes.original.exists()
    assert fakes.original.name in capsys.readouterr().out


@pytest.mark.parametrize("flags", [[], ["-k"]])
@pytest.mark.parametrize("missing", [1, 2])
def test_missing_tracks_keep_audio_and_exit_1(fakes, run, tracklist, capsys, flags, missing):
    fakes.missing = missing

    with pytest.raises(SystemExit) as excinfo:
        run("u", tracklist, *flags)

    captured = capsys.readouterr()
    assert excinfo.value.code == 1
    assert fakes.original.exists()
    assert "All done" not in captured.out
    assert f"{missing} of 2 tracks were not saved" in captured.err
    assert fakes.original.name in captured.out


def test_unreadable_audio_is_kept(fakes, run, tracklist, capsys):
    fakes.split_error = Exception("Failed to load audio file: bad")

    with pytest.raises(SystemExit) as excinfo:
        run("u", tracklist)

    assert excinfo.value.code == 1
    assert fakes.original.exists()
    assert "Failed to load audio file" in capsys.readouterr().err


def test_second_run_preserves_kept_original(fakes, run, tracklist):
    run("u", tracklist, "-k")
    fakes.original.write_bytes(b"first")

    run("u", tracklist, "-k")

    assert fakes.original.read_bytes() == b"first"
    assert fakes.original.with_name("Video (original) (2).webm").exists()


def test_failed_download_preserves_kept_original(fakes, run, tracklist):
    run("u", tracklist, "-k")
    fakes.download_error = RuntimeError("boom")

    with pytest.raises(SystemExit):
        run("u", tracklist)

    assert fakes.original.exists()


def test_rename_failure_warns_and_exits_1(fakes, run, tracklist, capsys, monkeypatch):
    def fail(*args):
        raise OSError("locked")

    monkeypatch.setattr(yas, "keep_original", fail)

    with pytest.raises(SystemExit) as excinfo:
        run("u", tracklist, "-k")

    captured = capsys.readouterr()
    assert excinfo.value.code == 1
    assert fakes.temp_file.exists()
    assert fakes.temp_file.name in captured.err
    assert "next run" in captured.err
    assert "All done" not in captured.out


def test_old_temp_file_in_current_dir_is_untouched(fakes, run, tracklist, tmp_path):
    old = tmp_path / "audio_temp.mp3"
    old.write_bytes(b"old")

    run("u", tracklist)

    assert old.read_bytes() == b"old"


def test_invalid_line_exits_before_download(fakes, run, write_tracklist, capsys):
    path = write_tracklist("0:00 - A\n0:99 - B\n")

    with pytest.raises(SystemExit) as excinfo:
        run("u", str(path))

    assert excinfo.value.code == 1
    assert fakes.download_calls == []
    assert "Line 2" in capsys.readouterr().err


def test_output_encoding_without_the_characters(fakes, run, write_tracklist, monkeypatch):
    """Redirected output on Windows uses cp1252, which has no "✓" or Japanese."""
    path = write_tracklist("0:00 - 音楽\n1:00 - Canção\n")
    fakes.missing = 1
    out, err = (io.TextIOWrapper(io.BytesIO(), encoding="cp1252") for _ in range(2))
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)

    with pytest.raises(SystemExit):
        run("u", str(path))

    out.flush()
    err.flush()
    stdout = out.buffer.getvalue().decode("cp1252")
    assert len(fakes.split_calls) == 1
    assert "\\u2713 Found 2 tracks" in stdout
    assert "\\u97f3\\u697d" in stdout
    assert "Canção" in stdout
    assert "1 of 2 tracks were not saved" in err.buffer.getvalue().decode("cp1252")


def test_quality_is_forwarded_to_split_only(fakes, run, tracklist):
    run("u", tracklist, "-q", "192")

    assert "quality" not in fakes.download_calls[0][1]
    assert fakes.split_calls[0][1]["bitrate"] == "192k"


def test_download_failure_exits_1(fakes, run, tracklist, capsys):
    fakes.download_error = RuntimeError("boom")

    with pytest.raises(SystemExit) as excinfo:
        run("u", tracklist)

    assert excinfo.value.code == 1
    assert "boom" in capsys.readouterr().err


def test_lists_hour_long_timestamps(fakes, run, write_tracklist, capsys):
    path = write_tracklist("1:23:45 - Long\n")

    run("u", str(path))

    assert "1:23:45 - Long" in capsys.readouterr().out
