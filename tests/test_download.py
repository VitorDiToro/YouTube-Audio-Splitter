from pathlib import Path

import pytest
import yt_dlp

import youtube_audio_splitter as yas


class FakeYDL:
    """Fake yt_dlp.YoutubeDL: records options and writes the expected .mp3."""

    instances: list["FakeYDL"] = []
    error: Exception | None = None
    create_file: bool = True

    def __init__(self, opts: dict):
        self.opts = opts
        FakeYDL.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def extract_info(self, url: str, download: bool):
        if FakeYDL.error is not None:
            raise FakeYDL.error
        if FakeYDL.create_file:
            Path(self.opts["outtmpl"].replace("%(ext)s", "mp3")).write_bytes(b"fake mp3")
        return {"title": "Fake"}


@pytest.fixture
def fake_ydl(monkeypatch):
    FakeYDL.instances = []
    FakeYDL.error = None
    FakeYDL.create_file = True
    monkeypatch.setattr(yas.yt_dlp, "YoutubeDL", FakeYDL)
    monkeypatch.setattr(
        yas, "youtube_runtime_options", lambda: {"js_runtimes": {"node": {"path": "node"}}}
    )
    return FakeYDL


@pytest.fixture
def base(tmp_path) -> str:
    return str(tmp_path / "audio_temp")


def test_returns_mp3_path(fake_ydl, base):
    result = yas.download_audio("u", output_path=base)

    assert result == base + ".mp3"
    assert Path(result).exists()


def test_passes_expected_options(fake_ydl, base):
    yas.download_audio("u", output_path=base, quality="192")

    opts = fake_ydl.instances[0].opts
    assert opts["noplaylist"] is True
    assert opts["postprocessors"][0]["preferredquality"] == "192"
    assert "node" in opts["js_runtimes"]


def test_removes_stale_temp_files(fake_ydl, base, capsys):
    for ext in (".mp3", ".webm", ".m4a"):
        Path(base + ext).write_bytes(b"old")

    yas.download_audio("u", output_path=base)

    assert not Path(base + ".webm").exists()
    assert not Path(base + ".m4a").exists()
    assert Path(base + ".mp3").read_bytes() == b"fake mp3"
    stdout = capsys.readouterr().out
    for ext in (".mp3", ".webm", ".m4a"):
        assert f"Removing existing temporary file: {base}{ext}" in stdout


def test_download_error_becomes_runtime_error(fake_ydl, base):
    fake_ydl.error = yt_dlp.utils.DownloadError("boom")

    with pytest.raises(RuntimeError, match="Failed to download audio") as excinfo:
        yas.download_audio("u", output_path=base)

    assert "yt-dlp[default]" in str(excinfo.value)
    assert excinfo.value.__cause__ is fake_ydl.error


def test_missing_file_after_download(fake_ydl, base):
    fake_ydl.create_file = False

    with pytest.raises(FileNotFoundError):
        yas.download_audio("u", output_path=base)
