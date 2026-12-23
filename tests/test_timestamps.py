import pytest

import youtube_audio_splitter as yas


@pytest.mark.parametrize(
    ("text", "ms"),
    [
        ("0:00", 0),
        ("03:45", 225_000),
        ("1:23:45", 5_025_000),
        (" 2:05 ", 125_000),
        ("90:00", 5_400_000),
    ],
)
def test_parses_valid(text, ms):
    assert yas.parse_timestamp(text) == ms


@pytest.mark.parametrize("text", ["45", "1:2:3:4", "a:bc"])
def test_rejects_invalid(text):
    with pytest.raises(ValueError):
        yas.parse_timestamp(text)


@pytest.mark.parametrize("text", ["0:99", "0:60", "1:00:60", "1:75:00", "1:60:00"])
def test_rejects_out_of_range(text):
    with pytest.raises(ValueError, match="59"):
        yas.parse_timestamp(text)


@pytest.mark.parametrize("text", ["0:00", "1:05", "59:59", "1:00:00", "1:23:45"])
def test_format_time(text):
    assert yas.format_time(yas.parse_timestamp(text)) == text
