from pathlib import Path

import pytest

import youtube_audio_splitter as yas


def test_supported_separators(write_tracklist):
    path = write_tracklist("0:00 - A\n1:00 – B\n2:00 — C\n3:00 | D\n4:00 : E\n")

    tracks = yas.parse_tracklist(str(path))

    assert [name for _, name in tracks] == ["A", "B", "C", "D", "E"]
    assert [ms for ms, _ in tracks] == [0, 60_000, 120_000, 180_000, 240_000]


def test_skips_blank_and_comment_lines(write_tracklist):
    path = write_tracklist("# comment\n\n0:00 - A\n")

    assert yas.parse_tracklist(str(path)) == [(0, "A")]


def test_sorts_by_timestamp(write_tracklist):
    path = write_tracklist("2:00 - B\n0:00 - A\n")

    assert yas.parse_tracklist(str(path)) == [(0, "A"), (120_000, "B")]


def test_warns_on_invalid_line(write_tracklist, capsys):
    path = write_tracklist("0:00 - A\nlixo\n")

    assert yas.parse_tracklist(str(path)) == [(0, "A")]
    assert "Invalid format on line 2" in capsys.readouterr().out


def test_warns_on_duplicate_timestamp(write_tracklist, capsys):
    path = write_tracklist("1:00 - A\n1:00 - B\n")

    yas.parse_tracklist(str(path))

    assert "Duplicate timestamp at 60s" in capsys.readouterr().out


def test_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        yas.parse_tracklist(str(tmp_path / "missing.txt"))


def test_no_valid_tracks(write_tracklist):
    path = write_tracklist("# only\n# comments\n")

    with pytest.raises(ValueError, match="No valid tracks"):
        yas.parse_tracklist(str(path))


def test_names_are_sanitized(write_tracklist):
    path = write_tracklist("0:00 - AC/DC: Live?\n")

    assert yas.parse_tracklist(str(path)) == [(0, "ACDC Live")]


def test_reads_utf8_names(write_tracklist):
    path = write_tracklist("0:00 - Canção do Mar\n")

    assert yas.parse_tracklist(str(path)) == [(0, "Canção do Mar")]


@pytest.mark.xfail(
    reason="bug conhecido: comentário inline (#) entra no nome da faixa",
    strict=True,
    raises=AssertionError,
)
def test_inline_comment_is_not_part_of_name(write_tracklist):
    path = write_tracklist("03:45 - Faixa  # nota\n")

    assert yas.parse_tracklist(str(path)) == [(225_000, "Faixa")]


def test_tests_run_inside_tmp_path(tmp_path):
    assert Path.cwd() == tmp_path


def test_youtube_dl_is_guarded():
    with pytest.raises(AssertionError, match="must be faked"):
        yas.yt_dlp.YoutubeDL({})
