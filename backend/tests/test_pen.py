"""The teacher's red ticks and crosses are found by code, not by AI (services/pen.py)."""
import io

import pytest
from PIL import Image, ImageDraw, ImageFilter

from app.services import pen, vision

RED, PALE, BLUE, INK = (200, 40, 45), (196, 142, 160), (40, 60, 170), (40, 40, 45)
PAPER = (201, 206, 218)


def tick(d, x, y, s, color, width=4):
    d.line([(x, y + s * .55), (x + s * .3, y + s), (x + s, y)], fill=color, width=width, joint="curve")


def cross(d, x, y, s, color, width=4):
    d.line([(x, y), (x + s, y + s * .95)], fill=color, width=width)
    d.line([(x + s * .95, y), (x, y + s)], fill=color, width=width)


def page(signs, color=RED, size=44):
    """One printed line and one sign per row."""
    im = Image.new("RGB", (1100, 1500), PAPER)
    d = ImageDraw.Draw(im)
    for i, kind in enumerate(signs):
        y = 90 + i * 150
        d.text((70, y), f"{i + 1}) Find the acceleration of a body, then xv 4 kg (a) 12 (b) 30", fill=INK, font_size=30)
        {"tick": tick, "cross": cross}[kind](d, 900, y, size, color)
    return im


def photo(im, quality=75, angle=3):
    out = io.BytesIO()
    im.rotate(angle, expand=True, fillcolor=(60, 50, 45), resample=Image.BICUBIC).filter(ImageFilter.GaussianBlur(.9)).save(out, "JPEG", quality=quality)
    return Image.open(out).convert("RGB")


SIGNS = ["tick", "cross", "tick", "tick", "cross", "cross"]


@pytest.mark.parametrize("color", [RED, PALE])
@pytest.mark.parametrize("angle", [-6, 0, 5])
def test_red_signs_are_found_and_never_mixed_up(color, angle):
    found = sorted(pen.find(photo(page(SIGNS, color), angle=angle)), key=lambda s: s[1][1])
    assert [k for k, _ in found] == SIGNS


def test_print_and_other_pens_are_not_signs():
    assert pen.find(photo(page([]))) == []
    assert pen.find(photo(page(SIGNS, BLUE))) == []                 # the student's colour: left to the AI
    im = page([])
    d = ImageDraw.Draw(im)
    d.text((600, 700), "15 m/s", fill=RED, font_size=40)            # what the teacher wrote
    d.ellipse([200, 900, 280, 960], outline=RED, width=4)
    d.line([(400, 900), (460, 960)], fill=RED, width=4)
    assert pen.find(photo(im)) == []


def test_a_picture_on_the_page_is_not_a_sign_and_a_curved_cross_is():
    im = page([])
    d = ImageDraw.Draw(im)
    tick(d, 700, 600, 50, (170, 110, 70), 8)                        # a brown arm in a cartoon
    d.ellipse([560, 560, 700, 700], fill=(60, 45, 40))
    d.line([(400, 900), (414, 899), (424, 905), (452, 930)], fill=PALE, width=5)  # starts with a hook
    d.line([(446, 892), (412, 940)], fill=PALE, width=5)
    assert [k for k, _ in pen.find(photo(im))] == ["cross"]


def test_the_table_around_the_paper_is_cut_away():
    im = Image.new("RGB", (2000, 2600), (50, 40, 35))
    im.paste(page(SIGNS), (450, 500))
    cut = pen.trim(im)
    assert 1080 < cut.width < 1200 and 1480 < cut.height < 1620
    whole = page(SIGNS)
    assert pen.trim(whole).size == whole.size                       # nothing to cut


def test_the_ai_gets_numbers_and_the_code_knows_what_they_mean(monkeypatch):
    out = io.BytesIO()
    page(["tick", "cross", "tick", "cross"]).save(out, "JPEG", quality=90)
    asked = []
    # the AI says where each number is. It may not add a sign of its own, or give one sign to two questions
    reply = "1 | a | x | #1 | ? | ? | -\n2 | b | y | #2 | ? | ? | -\n3 | c | z | TICK | ? | ? | -\n" \
            "4 | d | z | #4 | ? | ? | -\n5 | e | z | #4 | ? | ? | -\n6 | f | z | NONE | ? | ? | -"
    monkeypatch.setattr(vision, "_ask", lambda img, after: asked.append(after) or (reply, True))
    rows, _ = vision.read_page(out.getvalue())
    assert "#1, #2, #3, #4" in asked[0]
    assert [(r["marks"], r["max_marks"]) for r in rows[:2]] == [(1, 1), (0, 1)]
    assert all(r["marks"] is None and r["sign"] is None for r in rows[2:])
