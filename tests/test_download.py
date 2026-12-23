from pathlib import Path

import pytest
import yt_dlp

import youtube_audio_splitter as yas


class FakeYDL:
    """Fake yt_dlp.YoutubeDL: records options and writes the expected .mp3."""

    instances: list["FakeYDL"] = []
    error: Exception | None = None
    create_file: bool = True
    title: str | None = "Fake"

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
            path = self.opts["outtmpl"] % {"ext": "mp3"}
            Path(path).write_bytes(b"fake mp3")
        return {"title": FakeYDL.title}


@pytest.fixture
def fake_ydl(monkeypatch):
    FakeYDL.instances = []
    FakeYDL.error = None
    FakeYDL.create_file = True
    FakeYDL.title = "Fake"
    monkeypatch.setattr(yas.yt_dlp, "YoutubeDL", FakeYDL)
    monkeypatch.setattr(
        yas, "youtube_runtime_options", lambda: {"js_runtimes": {"node": {"path": "node"}}}
    )
    return FakeYDL


@pytest.fixture
def base(tmp_path) -> str:
    return str(tmp_path / "audio_temp")


def test_returns_mp3_path_and_title(fake_ydl, base):
    audio_file, title = yas.download_audio("u", output_path=base)

    assert audio_file == base + ".mp3"
    assert Path(audio_file).exists()
    assert title == "Fake"


def test_missing_title_falls_back_to_unknown(fake_ydl, base):
    fake_ydl.title = None

    assert yas.download_audio("u", output_path=base)[1] == "Unknown"


def test_percent_sign_in_output_dir(fake_ydl, tmp_path):
    folder = tmp_path / "100% Hits"
    folder.mkdir()

    audio_file, _ = yas.download_audio("u", output_path=str(folder / "audio_temp"))

    assert Path(audio_file) == folder / "audio_temp.mp3"
    assert Path(audio_file).exists()


def test_cleanup_only_touches_temp_files(fake_ydl, base, tmp_path):
    partial = tmp_path / "audio_temp.webm.part"
    partial.write_bytes(b"old")
    kept = tmp_path / "Fake (original).mp3"
    kept.write_bytes(b"kept")

    yas.download_audio("u", output_path=base)

    assert not partial.exists()
    assert kept.read_bytes() == b"kept"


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
