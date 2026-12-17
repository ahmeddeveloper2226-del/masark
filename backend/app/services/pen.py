"""Finds the teacher's red ticks and crosses on a photo by looking at the strokes themselves, without AI.

Why: on a dense page the vision AI mixes up small signs, and tends to report what the answer deserves instead of
what was drawn. Here the red ink is separated from the print and from the student's pen by its colour, and a sign is
recognised by its shape. Each sign found is covered with a NUMBERED label before the AI sees the page: the AI only
says which number stands next to which question, and never learns whether it was a tick or a cross.

Signs in another colour, or of another shape, are not found here: the AI reads those as before.
"""
from __future__ import annotations

from math import hypot

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

WORK = 2200        # the side of the picture the strokes are looked for in
REDNESS = 4        # how much redder than the paper around it ink has to be (pale pens on a phone photo: 5-12)
PRINT = 0.1         # the edge of dark print is up to this red for how dark it is
PEN = 0.16         # red / dark: red pens measure 0.2 and more, print and stickers 0.14 and less
BESIDE = 0.35       # this much of a sign may touch darker print
BROWN = 0.5         # blue lost / red gained: a red pen 0.05-0.35, skin, wood and yellow in a picture 0.7 and more
MAX_SIGNS = 60
Box = tuple[int, int, int, int]


def trim(img: Image.Image) -> Image.Image:
    """Cuts away the dark table, or the black bars of a screenshot, around the paper."""
    return img.crop(paper_box(img))


def paper_box(img: Image.Image) -> Box:
    whole = (0, 0, img.width, img.height)
    small = img.convert("L")
    small.thumbnail((240, 240))
    w, h = small.size
    hist, seen, level = small.histogram(), 0, 255
    while level and seen < w * h * 0.12:
        seen += hist[level]
        level -= 1
    mask = small.filter(ImageFilter.MedianFilter(5)).point(lambda v: 255 if v > level * 0.5 else 0)
    parts = _pieces(mask)
    if not parts:
        return whole
    (x0, y0, x1, y1), _ = max(parts, key=lambda p: len(p[1]))
    share = (x1 - x0 + 1) * (y1 - y0 + 1) / (w * h)
    if not 0.12 < share < 0.92:
        return whole
    k, pad = img.width / w, 3
    return (int(max(0, x0 - pad) * k), int(max(0, y0 - pad) * k),
            min(img.width, int(min(w, x1 + 1 + pad) * k)), min(img.height, int(min(h, y1 + 1 + pad) * k)))


def _written_rows(img: Image.Image) -> list[bool]:
    """For every 1/400 of the height: is anything written there? Shade, folds and what shines through the paper is not."""
    small = img.convert("L").resize((300, 400), Image.BOX)
    detail = img.convert("L").resize((min(1200, img.width), 400 * 3), Image.LANCZOS)
    strokes = ImageChops.subtract(detail.filter(ImageFilter.GaussianBlur(9)), detail)            # darker than its surroundings
    strong = strokes.point(lambda v: 255 if v > 18 else 0).resize((300, 400), Image.BOX).tobytes()
    del small
    return [sum(1 for v in strong[y * 300:(y + 1) * 300] if v > 20) >= 3 for y in range(400)]


def squeeze(img: Image.Image) -> Image.Image:
    """Takes out the empty strips of a page ("Solution: ......"), so that what is written can be shown larger."""
    rows = _written_rows(img)
    if not any(rows):
        return img
    margin, keep = 7, [False] * 400                         # a little air stays around everything
    for y, full in enumerate(rows):
        if full:
            for i in range(max(0, y - margin), min(400, y + margin + 1)):
                keep[i] = True
    if sum(keep) > 350:
        return img
    parts, y = [], 0
    while y < 400:
        if keep[y]:
            end = y
            while end < 400 and keep[end]:
                end += 1
            parts.append(img.crop((0, y * img.height // 400, img.width, end * img.height // 400)))
            y = end
        y += 1
    out = Image.new("RGB", (img.width, sum(p.height for p in parts)))
    top = 0
    for p in parts:
        out.paste(p, (0, top))
        top += p.height
    return out


def strips(img: Image.Image, most: int = 5) -> list[Image.Image]:
    """A page in low strips, cut where the least is written: only in a strip are small print and powers large enough to be
    read as they are."""
    count = min(most, max(1, round(img.height / (0.32 * img.width))))
    if count == 1:
        return [img]
    rows, step = _written_rows(img), 400 / count
    cuts, out = [0], []
    for k in range(1, count):
        around = range(max(cuts[-1] + 20, int((k - 0.4) * step)), min(390, int((k + 0.4) * step)))
        cuts.append(min(around, key=lambda y: (sum(rows[max(0, y - 2):y + 3]), abs(y - k * step))))
    for top, bottom in zip(cuts, [*cuts[1:], 400]):
        over = 0 if not any(rows[max(0, top - 2):top + 2]) else 8          # no empty place: a little is shown on both
        out.append(img.crop((0, max(0, top - over) * img.height // 400, img.width, bottom * img.height // 400)))
    return out


def _pieces(mask: Image.Image) -> list[tuple[Box, list[int]]]:
    """Connected parts of a black and white picture -> (box, pixel positions)."""
    w, h = mask.size
    px = bytearray(mask.tobytes())
    out, start = [], px.find(255)
    while start >= 0:
        stack, found = [start], []
        px[start] = 0
        x0 = x1 = start % w
        y0 = y1 = start // w
        while stack:
            p = stack.pop()
            found.append(p)
            y, x = divmod(p, w)
            x0, x1, y0, y1 = min(x0, x), max(x1, x), min(y0, y), max(y1, y)
            for q, ok in ((p - 1, x > 0), (p + 1, x < w - 1), (p - w, y > 0), (p + w, y < h - 1)):
                if ok and px[q]:
                    px[q] = 0
                    stack.append(q)
        out.append(((x0, y0, x1, y1), found))
        start = px.find(255, start + 1)
    return out


def _largest(points: list[int], w: int) -> list[int]:
    """The biggest connected part (8 neighbours) of these pixel positions."""
    left, best = set(points), []
    while len(left) > len(best):
        stack, part = [left.pop()], []
        while stack:
            p = stack.pop()
            part.append(p)
            for q in (p - 1, p + 1, p - w, p + w, p - w - 1, p - w + 1, p + w - 1, p + w + 1):
                if q in left:
                    left.remove(q)
                    stack.append(q)
        if len(part) > len(best):
            best = part
    return best


def _along(points: list[tuple[int, int]], lines: list[tuple], slack: float) -> bool:
    """Is this drawing these straight lines and nothing else? Hand-drawn lines bend a little: `slack`."""
    ink = set(points)

    def gap(x: int, y: int, line: tuple) -> float:
        (ax, ay), (bx, by) = line
        dx, dy = bx - ax, by - ay
        t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / ((dx * dx + dy * dy) or 1)))
        return hypot(x - ax - t * dx, y - ay - t * dy)

    if sum(min(gap(x, y, ln) for ln in lines) <= slack for x, y in points) < 0.93 * len(points):
        return False
    r = int(slack) + 1
    for (ax, ay), (bx, by) in lines:                        # and each line is drawn all the way
        steps = max(4, int(hypot(bx - ax, by - ay) / 2))
        there = sum(any((round(ax + (bx - ax) * i / steps) + u, round(ay + (by - ay) * i / steps) + v) in ink
                        for u in range(-r, r + 1) for v in range(-r, r + 1)) for i in range(steps + 1))
        if there < 0.85 * (steps + 1):
            return False
    return True


def _meet(a, b, c, d) -> bool:
    """Do the lines a-b and c-d cross well inside both of them?"""
    r, s = (b[0] - a[0], b[1] - a[1]), (d[0] - c[0], d[1] - c[1])
    turn = r[0] * s[1] - r[1] * s[0]
    if abs(turn) < 0.4 * hypot(*r) * hypot(*s):             # nearly the same direction
        return False
    q = (c[0] - a[0], c[1] - a[1])
    t, u = (q[0] * s[1] - q[1] * s[0]) / turn, (q[0] * r[1] - q[1] * r[0]) / turn
    # four real arms: every end stands well away from the other line
    arms = [abs(turn) / hypot(*s) * t, abs(turn) / hypot(*s) * (1 - t), abs(turn) / hypot(*r) * u, abs(turn) / hypot(*r) * (1 - u)]
    return 0.17 < t < 0.83 and 0.17 < u < 0.83 and min(arms) >= 0.22 * max(hypot(*r), hypot(*s)) * 0.75


def shape(points: list[tuple[int, int]], box: Box) -> str | None:
    """ "tick" (one bent line, the long part going up to the right), "cross" (two lines crossing in their middle),
    or None for anything that is not clearly one of them."""
    x0, y0, x1, y1 = box
    w, h = x1 - x0 + 1, y1 - y0 + 1
    size = max(w, h)
    if not 0.35 < w / h < 3.2:
        return None
    slack = max(2.0, 0.15 * size)

    a, b = min(points, key=lambda p: p[0] / w + p[1] / h), max(points, key=lambda p: p[0] / w + p[1] / h)
    c, d = min(points, key=lambda p: p[0] / w - p[1] / h), max(points, key=lambda p: p[0] / w - p[1] / h)
    if min(w, h) >= 18 and 0.45 < w / h < 2.2 and min(hypot(b[0] - a[0], b[1] - a[1]), hypot(d[0] - c[0], d[1] - c[1])) > 0.5 * hypot(w, h) and _meet(a, b, c, d) \
            and _along(points, [(a, b), (c, d)], max(2.0, 0.17 * min(w, h))):
        return "cross"

    low = [p for p in points if p[1] >= y1 - 0.08 * h]
    turn = (sum(x for x, _ in low) / len(low), y1 - 0.04 * h)
    left = min((p for p in points if p[0] <= x0 + 0.12 * w), key=lambda p: p[1])
    right = d
    short, long = hypot(turn[0] - left[0], turn[1] - left[1]), hypot(right[0] - turn[0], right[1] - turn[1])
    if long < 1.2 * short or short < 0.18 * size or turn[0] > x0 + 0.62 * w or turn[1] - left[1] < 0.15 * h \
            or turn[1] - right[1] < 0.4 * h or right[0] < x1 - 0.15 * w:
        return None
    return "tick" if _along(points, [(left, turn), (turn, right)], slack) else None


def find(img: Image.Image) -> list[tuple[str, Box]]:
    """-> [("tick" | "cross", box in the pixels of img)], in no special order."""
    small = img.convert("RGB")
    k = min(2.0, WORK / max(small.size))                    # small photos are enlarged: a shape needs some room
    small = small.resize((round(small.width * k), round(small.height * k)), Image.LANCZOS)
    w, h = small.size
    soft = small.filter(ImageFilter.GaussianBlur(0.8))
    paper = small.resize((max(1, w // 8), max(1, h // 8))).filter(ImageFilter.MedianFilter(9)) \
        .filter(ImageFilter.GaussianBlur(3)).resize((w, h)).convert("YCbCr").split()
    light, blue, red = soft.convert("YCbCr").split()
    redder = ImageChops.subtract(ImageChops.subtract(red, paper[2]), ImageChops.subtract(blue, paper[1]))
    dark = ImageChops.subtract(paper[0], light)
    # print is much darker than it is red: leaving it out pixel by pixel parts a sign from the text it touches
    own = ImageChops.subtract(redder, dark.point(lambda v: int(v * PRINT)))
    ink = own.point(lambda v: 255 if v >= REDNESS - 1 else 0)
    less_blue = ImageChops.subtract(paper[1], blue).tobytes()
    darker, red_by, own_by, ink_by = dark.tobytes(), redder.tobytes(), own.tobytes(), ink.tobytes()

    side = max(w, h)
    marks: dict[Box, str | None] = {}                       # by box: two halves of one sign are found twice
    for box, found in _pieces(ink.filter(ImageFilter.MaxFilter(5))):
        real = [p for p in found if ink_by[p]]
        if len(real) < 12:
            continue
        # colour is blurry in a phone photo: it says where the mark is, the sharper brightness says what shape it has
        strong = sorted(darker[p] for p in real)[int(len(real) * 0.9)]
        x0, y0, x1, y1 = box
        more = int(max(x1 - x0, y1 - y0) * 0.35) + 2        # a pale second stroke may lie outside the part found by colour
        if more > side * 0.08:
            continue
        area = [y * w + x for y in range(max(0, y0 - more), min(h, y1 + more + 1))
                for x in range(max(0, x0 - more), min(w, x1 + more + 1)) if own_by[y * w + x] >= 1]
        # a pale pen needs a low bar and a thick one a high bar: looked at with several, and they may not disagree
        kinds, first = set(), None
        for bar in (0.45, 0.33, 0.25, 0.17):
            stroke = _largest([p for p in area if darker[p] > max(4, bar * strong)], w)
            # dark print has a reddish edge too, but is far darker than it is red
            if len(stroke) < 12 or sum(red_by[p] for p in stroke) < PEN * sum(darker[p] for p in stroke):
                continue
            ys, xs = [p // w for p in stroke], [p % w for p in stroke]
            b = (min(xs), min(ys), max(xs), max(ys))
            bw, bh = b[2] - b[0] + 1, b[3] - b[1] + 1
            first = first or b
            if not side * 0.009 < max(bw, bh) < side * 0.13 or min(bw, bh) < side * 0.005 or len(stroke) > 0.62 * bw * bh:
                continue                                    # too small or large, or a filled shape
            kind = shape([(p % w, p // w) for p in stroke], b)
            # the reddish edge of a printed letter runs along dark print; a pen stands on paper and crosses it at most
            if kind and sum(any(0 <= q < w * h and not own_by[q] and darker[q] > 1.25 * strong for q in
                                (p - 2, p + 2, p - 2 * w, p + 2 * w)) for p in stroke) < BESIDE * len(stroke) \
                    and sum(less_blue[p] for p in stroke) < BROWN * sum(red_by[p] for p in stroke) \
                    and _alone(stroke, darker, 0.55 * strong, w, h):
                kinds.add(kind)
                first = b
        if first:
            marks[first] = kinds.pop() if len(kinds) == 1 else None

    out = [(kind, b) for b, kind in marks.items() if kind and not _in_a_word(b, [o for o in marks if o != b])]
    out.sort(key=lambda s: -(s[1][2] - s[1][0]) * (s[1][3] - s[1][1]))
    out = [s for i, s in enumerate(out) if not any(_over(s[1], o[1]) for o in out[:i])]  # one sign seen twice
    if len(out) > MAX_SIGNS:
        return []  # a page printed in red: nothing can be told apart
    k = img.width / w
    return [(kind, (int(b[0] * k), int(b[1] * k), int((b[2] + 1) * k), int((b[3] + 1) * k))) for kind, b in out]


def _alone(stroke: list[int], darker: bytes, bar: float, w: int, h: int) -> bool:
    """Paper all around it? A piece of a picture or of a frame goes on in some direction."""
    own = set(stroke)
    around = {q for p in stroke for j in (-4, 0, 4) for i in (-4, 0, 4) if 0 <= (q := p + i + j * w) < w * h} - own
    return sum(darker[q] > bar for q in around) < 0.3 * len(around)


def _over(a: Box, b: Box) -> bool:
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def _in_a_word(box: Box, others: list[Box]) -> bool:
    """An x or v inside the teacher's handwriting is a letter: it has letters of its size on both sides, or close by."""
    x0, y0, x1, y1 = box
    h = y1 - y0 + 1
    left = right = False
    for a0, b0, a1, b1 in others:
        oh = b1 - b0 + 1
        if min(y1, b1) - max(y0, b0) < 0.4 * min(h, oh) or not 0.45 < oh / h < 2.2:
            continue
        left |= 0 <= x0 - a1 < 0.7 * h
        right |= 0 <= a0 - x1 < 0.7 * h
    return left and right


def label(img: Image.Image, signs: list[tuple[str, Box]]) -> tuple[Image.Image, dict[int, str]]:
    """The page with every sign covered by a numbered box -> (picture, {number: "tick" | "cross"})."""
    out = img.convert("RGB").copy()
    d = ImageDraw.Draw(out)
    names = {}
    least = max(out.size) // 62
    for n, (kind, (x0, y0, x1, y1)) in enumerate(sorted(signs, key=lambda s: (s[1][1], s[1][0])), 1):
        names[n] = kind
        size = max(least, int((y1 - y0) * 0.95))
        font = ImageFont.load_default(int(size * 0.82))
        text = f"#{n}"
        tw = int(d.textlength(text, font=font)) + size // 3
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        left = min(max(0, cx - tw // 2), out.width - tw)
        d.rectangle([min(left, x0), cy - size // 2, max(left + tw, x1), cy + size // 2], fill=(255, 214, 0),
                    outline=(0, 0, 0), width=max(1, size // 16))
        d.text((left + tw / 2, cy), text, fill=(0, 0, 0), font=font, anchor="mm")
    return out, names


def fit(img: Image.Image, pixels: int = 2_000_000) -> Image.Image:
    """As large as the vision AI looks at (about 2 megapixels); a small paper is enlarged, at most 2 times."""
    k = min(2.0, (pixels / (img.width * img.height)) ** 0.5)
    return img if 0.97 < k < 1.03 else img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
