import os
import shutil
from pathlib import Path

import pytest
from pydub import AudioSegment
from pydub.generators import Sine

import youtube_audio_splitter as yas

TOLERANCE_MS = 100


@pytest.fixture(scope="session")
def sine_mp3(tmp_path_factory) -> Path:
    assert shutil.which("ffmpeg"), (
        "FFmpeg não encontrado no PATH: os testes de split exigem FFmpeg (veja README)"
    )
    path = tmp_path_factory.mktemp("audio") / "sine.mp3"
    Sine(440).to_audio_segment(duration=10_000).export(str(path), format="mp3", bitrate="128k")
    return path


@pytest.fixture
def out(tmp_path) -> Path:
    return tmp_path / "out" / "nested"


def duration_ms(path) -> int:
    return len(AudioSegment.from_mp3(str(path)))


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
    real_export = AudioSegment.export

    def flaky_export(self, path, *args, **kwargs):
        if "01 - A" in str(path):
            raise OSError("disk full")
        return real_export(self, path, *args, **kwargs)

    monkeypatch.setattr(AudioSegment, "export", flaky_export)

    assert yas.split_audio(str(sine_mp3), [(0, "A"), (3000, "B")], str(out), "128k") == 1
    assert "02 - B.mp3" in os.listdir(out)
