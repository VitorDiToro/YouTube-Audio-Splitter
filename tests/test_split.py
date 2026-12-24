import os
import shutil
import subprocess
from pathlib import Path

import pytest

import youtube_audio_splitter as yas

TOLERANCE_MS = 100


@pytest.fixture(scope="session")
def sine_mp3(tmp_path_factory) -> Path:
    assert shutil.which("ffmpeg") and shutil.which("ffprobe"), (
        "FFmpeg/ffprobe não encontrado no PATH: os testes de split exigem FFmpeg (veja README)"
    )
    path = tmp_path_factory.mktemp("audio") / "sine.mp3"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=10",
            "-codec:a",
            "libmp3lame",
            "-b:a",
            "128k",
            str(path),
        ],
        check=True,
    )
    return path


@pytest.fixture
def out(tmp_path) -> Path:
    return tmp_path / "out" / "nested"


def duration_ms(path) -> int:
    return yas.probe_duration_ms(str(path))


def test_creates_numbered_files(sine_mp3, out):
    tracks = [(0, "A"), (3000, "B"), (7000, "C")]

    yas.split_audio(str(sine_mp3), tracks, output_dir=str(out), bitrate="128k")

    assert sorted(os.listdir(out)) == ["01 - A.mp3", "02 - B.mp3", "03 - C.mp3"]


def test_track_durations(sine_mp3, out):
    total = duration_ms(sine_mp3)
    tracks = [(0, "A"), (3000, "B"), (7000, "C")]

    yas.split_audio(str(sine_mp3), tracks, output_dir=str(out), bitrate="128k")

    expected = {"01 - A.mp3": 3000, "02 - B.mp3": 4000, "03 - C.mp3": total - 7000}
    for name, ms in expected.items():
        assert abs(duration_ms(out / name) - ms) <= TOLERANCE_MS, name


def test_skips_track_past_end(sine_mp3, out, capsys):
    tracks = [(0, "A"), (20_000, "Late")]

    yas.split_audio(str(sine_mp3), tracks, output_dir=str(out), bitrate="128k")

    assert os.listdir(out) == ["01 - A.mp3"]
    stdout = capsys.readouterr().out
    assert "exceeds audio duration" in stdout
    assert "1/2 tracks saved" in stdout


def test_returns_zero_when_all_tracks_are_saved(sine_mp3, out):
    assert yas.split_audio(str(sine_mp3), [(0, "A"), (3000, "B")], str(out), "128k") == 0


def test_counts_track_past_end_as_missing(sine_mp3, out):
    assert yas.split_audio(str(sine_mp3), [(0, "A"), (20_000, "Late")], str(out), "128k") == 1


def test_counts_duplicate_timestamp_as_missing(sine_mp3, out):
    tracks = [(0, "A"), (3000, "B"), (3000, "C")]

    assert yas.split_audio(str(sine_mp3), tracks, str(out), "128k") == 1
    assert sorted(os.listdir(out)) == ["01 - A.mp3", "03 - C.mp3"]


def test_export_failure_is_counted_and_does_not_stop(sine_mp3, out, monkeypatch):
    real_run = subprocess.run

    def flaky_run(command, *args, **kwargs):
        if "01 - A.mp3" in " ".join(map(str, command)):
            raise subprocess.CalledProcessError(1, command, stderr="disk full")
        return real_run(command, *args, **kwargs)

    monkeypatch.setattr(yas.subprocess, "run", flaky_run)

    assert yas.split_audio(str(sine_mp3), [(0, "A"), (3000, "B")], str(out), "128k") == 1
    assert "02 - B.mp3" in os.listdir(out)


def test_calls_ffmpeg_once_per_track(sine_mp3, out, monkeypatch):
    real_run = subprocess.run
    commands = []

    def recording_run(command, *args, **kwargs):
        commands.append(list(command))
        return real_run(command, *args, **kwargs)

    monkeypatch.setattr(yas.subprocess, "run", recording_run)

    yas.split_audio(str(sine_mp3), [(0, "A"), (3000, "B")], str(out), "128k")

    ffmpeg_calls = [cmd for cmd in commands if Path(cmd[0]).name.lower().startswith("ffmpeg")]
    assert len(ffmpeg_calls) == 2
    for cmd, expected_start in zip(ffmpeg_calls, ["0.000", "3.000"], strict=True):
        assert cmd[cmd.index("-ss") + 1] == expected_start
        assert cmd[cmd.index("-codec:a") + 1] == "libmp3lame"
        assert cmd[cmd.index("-b:a") + 1] == "128k"
