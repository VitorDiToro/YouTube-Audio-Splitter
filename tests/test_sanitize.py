import youtube_audio_splitter as yas


def test_removes_invalid_characters():
    assert yas.sanitize_filename('AC/DC: Back <in> "Black"?|*') == "ACDC Back in Black"


def test_strips_dots_and_spaces():
    assert yas.sanitize_filename("  .Name.  ") == "Name"


def test_empty_becomes_untitled():
    assert yas.sanitize_filename("") == "Untitled"


def test_only_invalid_becomes_untitled():
    assert yas.sanitize_filename("...??") == "Untitled"


def test_preserves_unicode():
    assert yas.sanitize_filename("Canção Ñandú 東京") == "Canção Ñandú 東京"


def test_gate_probe():
    assert False, "temporary: proves ci-ok blocks a failing test"
