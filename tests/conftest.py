from collections.abc import Callable
from pathlib import Path

import pytest

import youtube_audio_splitter as yas


class _NoNetworkYoutubeDL:
    """Stand-in that fails loudly if a test reaches yt-dlp without a fake."""

    def __init__(self, *args, **kwargs):
        raise AssertionError("yt_dlp.YoutubeDL must be faked in tests")


@pytest.fixture(autouse=True)
def _isolate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Run every test inside its own tmp dir and block real yt-dlp usage."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(yas.yt_dlp, "YoutubeDL", _NoNetworkYoutubeDL)


@pytest.fixture
def write_tracklist(tmp_path: Path) -> Callable[..., Path]:
    """Write a tracklist file as UTF-8 and return its path."""

    def _write(text: str, name: str = "tracks.txt") -> Path:
        path = tmp_path / name
        path.write_text(text, encoding="utf-8")
        return path

    return _write
