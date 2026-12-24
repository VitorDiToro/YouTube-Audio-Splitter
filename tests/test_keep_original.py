from pathlib import Path

import pytest

import youtube_audio_splitter as yas


@pytest.fixture
def audio(tmp_path) -> Path:
    path = tmp_path / "audio_temp.mp3"
    path.write_bytes(b"new")
    return path


def test_renames_with_video_title(audio, tmp_path):
    result = yas.keep_original(str(audio), "My: Album?")

    assert Path(result) == tmp_path / "My Album (original).mp3"
    assert Path(result).read_bytes() == b"new"
    assert not audio.exists()


def test_never_overwrites_an_existing_original(audio, tmp_path):
    first = tmp_path / "Album (original).mp3"
    second = tmp_path / "Album (original) (2).mp3"
    first.write_bytes(b"first")
    second.write_bytes(b"second")

    result = yas.keep_original(str(audio), "Album")

    assert Path(result) == tmp_path / "Album (original) (3).mp3"
    assert first.read_bytes() == b"first"
    assert second.read_bytes() == b"second"


def test_keeps_native_extension(tmp_path):
    source = tmp_path / "audio_temp.webm"
    source.write_bytes(b"native")

    result = yas.keep_original(str(source), "Album")

    assert Path(result) == tmp_path / "Album (original).webm"
    assert Path(result).read_bytes() == b"native"
    assert not source.exists()


def test_long_multibyte_title_fits_file_name_limit(audio):
    result = Path(yas.keep_original(str(audio), "音" * 100))

    assert result.exists()
    assert len(result.name.encode("utf-8")) <= 255
