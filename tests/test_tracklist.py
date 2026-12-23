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


def test_lists_every_invalid_line(write_tracklist):
    path = write_tracklist("0:00 - A\nLado B\n0:99 - B\n\n2:00 - C\n1:75:00 - D\n")

    with pytest.raises(ValueError) as excinfo:
        yas.parse_tracklist(str(path))

    message = str(excinfo.value)
    assert "Line 2: Lado B" in message
    assert "Line 3: 0:99 - B" in message
    assert "Line 6: 1:75:00 - D" in message
    assert "Line 1" not in message
    assert "Line 5" not in message
    assert "#" in message


@pytest.mark.parametrize("line", ["1:23:4 - Faixa", "3:45 - # nota", "3:45 -", "1:00 Faixa"])
def test_malformed_lines_are_invalid(write_tracklist, line):
    path = write_tracklist(f"0:00 - A\n{line}\n")

    with pytest.raises(ValueError, match="Line 2"):
        yas.parse_tracklist(str(path))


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


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("Faixa  # nota", "Faixa"),
        ("Faixa\t#\tnota", "Faixa"),
        ("Symphony #5 # live", "Symphony #5"),
        ("Track #1", "Track #1"),
        ("Faixa #nota", "Faixa #nota"),
        ("C# Minor", "C# Minor"),
    ],
)
def test_inline_comment_needs_spaces_around_hash(write_tracklist, text, name):
    path = write_tracklist(f"03:45 - {text}\n")

    assert yas.parse_tracklist(str(path)) == [(225_000, name)]


@pytest.mark.parametrize("text", ["0:00 - A\n1:00 - B\n", "# comment\n0:00 - A\n1:00 - B\n"])
def test_reads_utf8_with_bom(tmp_path, text):
    path = tmp_path / "bom.txt"
    path.write_text(text, encoding="utf-8-sig")

    assert yas.parse_tracklist(str(path)) == [(0, "A"), (60_000, "B")]


def test_reads_readme_example(write_tracklist):
    readme = Path(yas.__file__).with_name("README.md").read_text(encoding="utf-8")
    example = readme.split("## 📝 Tracklist Format")[1].split("```")[1]

    names = [name for _, name in yas.parse_tracklist(str(write_tracklist(example)))]

    assert names == ["First Track", "Second Track", "Third Track", "Fourth Track", "Long Track"]


def test_tests_run_inside_tmp_path(tmp_path):
    assert Path.cwd() == tmp_path


def test_youtube_dl_is_guarded():
    with pytest.raises(AssertionError, match="must be faked"):
        yas.yt_dlp.YoutubeDL({})
