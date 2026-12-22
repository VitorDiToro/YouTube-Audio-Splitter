import pytest

import youtube_audio_splitter as yas


@pytest.mark.parametrize(
    ("text", "ms"),
    [
        ("0:00", 0),
        ("03:45", 225_000),
        ("1:23:45", 5_025_000),
        (" 2:05 ", 125_000),
    ],
)
def test_parses_valid(text, ms):
    assert yas.parse_timestamp(text) == ms


@pytest.mark.parametrize("text", ["45", "1:2:3:4", "a:bc"])
def test_rejects_invalid(text):
    with pytest.raises(ValueError):
        yas.parse_timestamp(text)


@pytest.mark.xfail(
    reason="bug conhecido: minutos/segundos >= 60 são aceitos (0:99)",
    strict=True,
    raises=pytest.fail.Exception,
)
def test_rejects_out_of_range_seconds():
    with pytest.raises(ValueError):
        yas.parse_timestamp("0:99")
