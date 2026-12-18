import pytest

from kobold import pictures
from tests import pictures_made as made


@pytest.mark.parametrize(("make", "kind"), [(made.png, "png"), (made.jpeg, "jpg"), (made.gif, "gif"), (made.webp, "webp")])
def test_a_picture_is_known_by_its_first_bytes_and_measured(make, kind):
    data = make(400, 600)
    assert pictures.kind_of(data) == kind, f"a {kind} should be recognised whatever its file is called"
    assert pictures.size_of(data) == (400, 600), f"a {kind} should give its width and height"


@pytest.mark.parametrize("data", [b"", b"not a picture", b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n"])
def test_what_is_not_a_whole_picture_has_no_size(data):
    assert pictures.size_of(data) is None, "broken or foreign bytes should be measured as nothing"


@pytest.mark.parametrize(
    ("data", "flaw"),
    [
        (b"", "no cover"),
        (b"<html>", "not a picture"),
        (made.png(120, 180), "small, 120×180"),
        (made.jpeg(600, 600), "not book-shaped, 600×600"),
        (made.jpeg(800, 500), "not book-shaped, 800×500"),
        (made.jpeg(400, 600), ""),
        (made.png(200, 300), ""),
    ],
)
def test_a_cover_is_poor_when_missing_small_or_not_book_shaped(data, flaw):
    assert pictures.flaw_of(data) == flaw, f"flaw_of should say {flaw!r}"


@pytest.mark.parametrize(("make", "media"), [(made.png, "image/png"), (made.jpeg, "image/jpeg")])
def test_a_picture_names_its_media_type(make, media):
    assert pictures.media_type(make(10, 10)) == media, f"media_type should be {media}"
