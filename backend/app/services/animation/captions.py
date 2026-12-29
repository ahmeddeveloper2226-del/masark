"""What is said at every step of an animation.

A sentence with a wrong word in it teaches the wrong thing, so for every scene of calculation the sentences are written here, by
hand, and filled with the numbers the scene worked out. Each is there twice: Egyptian Arabic, where {الإزاحة|displacement} is the word
of the Arabic schools and of the language schools, and English.
"""
from __future__ import annotations

import math
import re
from fractions import Fraction

from .scenes_maths import _n
from .scenes_world import _EL, _named, _shells, _z
from .stage import label, num, pretty

_AL = {"ال": "الـ ", "لل": "للـ ", "بال": "بالـ ", "وال": "والـ ", "فال": "فالـ "}
NAMES = dict(zip(_EL[1:], (x.split() for x in (
    "hydrogen الهيدروجين,helium الهيليوم,lithium الليثيوم,beryllium البيريليوم,boron البورون,carbon الكربون,nitrogen النيتروجين,oxygen الأكسجين,"
    "fluorine الفلور,neon النيون,sodium الصوديوم,magnesium الماغنسيوم,aluminium الألومنيوم,silicon السيليكون,phosphorus الفوسفور,sulfur الكبريت,"
    "chlorine الكلور,argon الأرجون,potassium البوتاسيوم,calcium الكالسيوم").split(","))))


def word(text: str, style: str) -> str:
    """{الإزاحة|displacement} in the words of this student."""
    def put(m):
        ar, en = m[1], m[2]
        if style == "ar_pure":
            return ar
        if "\u0600" <= en[0] <= "\u06ff":  # it says itself how it is joined: {للريبوسوم|للـ ribosome}
            return en
        front = next((a for a in ("بال", "وال", "فال", "لل", "ال") if ar.startswith(a)), "")
        return _AL.get(front, "") + en
    return re.sub(r"\{([^|{}]+)\|([^|{}]+)\}", put, text)


def _name(z: int, style: str) -> str:
    en, ar = NAMES[_EL[z]]
    return ar if style == "ar_pure" else f"الـ {en}" if style == "ar" else en


def write(kind: str, p: dict, facts: dict, style: str) -> list[str]:
    """The sentences of a scene of calculation, one for every step. [] for a scene that is told in words from the text."""
    make = globals().get(f"_{kind}")
    rows = make(p, facts, style) if make and kind in WRITTEN else []
    return [en if style == "en" else word(ar, style) for ar, en in rows]


# ----------------------------------------------------------------------------- mathematics
def _graph(p, facts, _):
    x, y, eq = (label(p.get("x"), 1) or "x")[0], label(p.get("y"), 6) or "y", pretty(p["f"])
    out = [(f"ده شكل `{y} = {eq}`: كل نقطة على {{المنحنى|curve}} بتقول `{y}` بكام عند كل `{x}`.", f"This is `{y} = {eq}`: every point on the curve tells you `{y}` for one `{x}`."),
           (f"امشي مع النقطة: `{x}` بيزيد، وبص على `{y}` بيطلع ولا بينزل.", f"Follow the point: `{x}` grows. Watch `{y}` go up or down.")]
    if "area" in facts:
        a, b = sorted(_n(v) for v in p["area"])
        low = (" واللي تحت الخط بيتحسب بالسالب.", " The piece under the line counts as minus.") if facts["below"] else ("", "")
        out.append((f"المساحة الملونة من `{num(a)}` لحد `{num(b)}` هي {{التكامل|integration}}، وطلعت `{num(facts['area'])}`.{low[0]}",
                    f"The coloured area from `{num(a)}` to `{num(b)}` is the integral. It is `{num(facts['area'])}`.{low[1]}"))
    elif "slope" in facts:
        at = num(_n(p["tangent"]))
        out.append((f"الخط الأصفر بيلمس {{المنحنى|curve}} عند `{x} = {at}`. ميله هو {{المشتقة|derivative}} هناك: `{num(facts['slope'])}`.",
                    f"The yellow line touches the curve at `{x} = {at}`. Its slope is the derivative there: `{num(facts['slope'])}`."))
    return out


def _scale(p, facts, _):
    a, b, c = (_n(p.get(k, d)) for k, d in (("a", 1), ("b", 0), ("c", 0)))
    v = (label(p.get("x"), 1) or "x")[0]
    out = [("{المعادلة|equation} زي ميزان البقال: الكفتين وزنهم زي بعض.", "An equation is like a grocer's scale: both pans weigh the same.")]
    if b:
        ar, en = (f"نشيل `{num(b)}` من الكفتين", f"Take `{num(b)}` off both pans") if b > 0 else (f"نزود `{num(-b)}` على الكفتين", f"Add `{num(-b)}` to both pans")
        out.append((f"{ar}، فيفضل الميزان متساوي، واللي على اليمين بقى `{num(c - b)}`.", f"{en}: the scale stays level, and `{num(c - b)}` is on the right."))
    if a != 1:
        out.append((f"نقسم الكفتين على `{num(a)}` بالتساوي: كل `{v}` نصيبه `{num((c - b) / a)}`.", f"Share both pans by `{num(a)}`: one `{v}` gets `{num((c - b) / a)}`."))
    return out


def _numberline(p, facts, _):
    at = _n(p.get("start", 0))
    out = [(f"نقف عند `{num(at)}` على خط الأعداد.", f"Stand at `{num(at)}` on the number line.")]
    for m in [_n(m) for m in p["moves"]][:4]:
        at += m
        n = num(abs(m))
        out.append((f"{'نزود' if m >= 0 else 'نطرح'} `{n}`: نمشي `{n}` ناحية {'اليمين' if m >= 0 else 'الشمال'} ونوصل لـ `{num(at)}`.",
                    f"{'Add' if m >= 0 else 'Take away'} `{n}`: walk `{n}` to the {'right' if m >= 0 else 'left'} and reach `{num(at)}`."))
    return out


def _parts(p, facts, _):
    t, k = int(_n(p["total"])), int(_n(p["take"]))
    f = Fraction(k, t)
    short = (f"، وبعد الاختصار `{f}`", f", or `{f}` when simplified") if f.denominator != t and k else ("", "")
    return [(f"دي حاجة كاملة، مقسومة `{t}` حتت زي بعض بالظبط.", f"One whole thing, cut into `{t}` equal pieces."),
            (f"ناخد `{k}` من الـ `{t}`: اللي خدناه فوق، وعدد الحتت كلها تحت.", f"Take `{k}` of the `{t}`: what we take is on top, all the pieces are below."),
            (f"يعني `{num(k / t * 100)}%` من الحاجة كلها{short[0]}.", f"That is `{num(k / t * 100)}%` of the whole{short[1]}.")]


def _rectangle(p, facts, _):
    return [("القوسين هما ضلعين مستطيل، وضربهم هو مساحته.", "The two brackets are the sides of a rectangle. Multiplying them gives its area."),
            ("كل حتة فوق بتتضرب في كل حتة على الجنب، فبيطلع أربع مساحات.", "Every piece on top multiplies every piece on the side: four areas."),
            ("نجمع الأربعة، والاتنين الزرق من نفس النوع فبيتجمعوا مع بعض.", "Add all four. The two blue ones are alike, so they join together.")]


def _triangle(p, facts, _):
    a, b = _n(p["up"]), _n(p["across"])
    c, show = num(math.hypot(a, b)), p.get("show")
    out = [(f"ده {{مثلث قائم الزاوية|right triangle}}: ضلع `{num(a)}` وضلع `{num(b)}` وبينهم زاوية `90°`.", f"A right triangle: the sides `{num(a)}` and `{num(b)}` meet at `90°`.")]
    if show in ("sin", "cos", "tan"):
        top, low = {"sin": (("المقابل", "opposite"), ("الوتر", "hypotenuse")), "cos": (("المجاور", "adjacent"), ("الوتر", "hypotenuse")),
                    "tan": (("المقابل", "opposite"), ("المجاور", "adjacent"))}[show]
        return [*out, (f"`{show} θ` يعني {{{top[0]}|{top[1]}}} على {{{low[0]}|{low[1]}}}: بص على الضلعين وهما بينوروا.",
                       f"`{show} θ` is the {top[1]} over the {low[1]}: watch the two sides light up.")]
    return [*out, (f"نربع الضلعين ونجمعهم، وبعدين ناخد {{الجذر التربيعي|square root}}: الضلع الطويل `{c}`.", f"Square both sides, add them, take the square root: the long side is `{c}`.")]


def _machine(p, facts, _):
    from .maths import read
    var = (label(p.get("x"), 1) or "x")[0]
    f = read(p["rule"], var)
    return [(f"{{الدالة|function}} زي مكنة: بتدخل لها `{var}` وبتطلع لك `{pretty(p['rule'])}`.", f"A function is a machine: `{var}` goes in, `{pretty(p['rule'])}` comes out."),
            *((f"دخل `{num(v)}`، حطيناه مكان `{var}`، وطلع `{num(f(v))}`.", f"`{num(v)}` goes in, takes the place of `{var}`, and `{num(f(v))}` comes out.")
              for v in [_n(x) for x in p["inputs"]][:3])]


def _bars(p, facts, _):
    rows = [(label(x[0], 16), _n(x[1])) for x in p["items"] if isinstance(x, list) and len(x) == 2][:5]
    big, small = max(rows, key=lambda x: x[1]), min(rows, key=lambda x: x[1])
    return [("كل عمود طوله على قد رقمه.", "Every bar is as tall as its number."),
            (f"أكبر واحد {big[0]}: `{num(big[1])}`، وأصغر واحد {small[0]}: `{num(small[1])}`.", f"The biggest is {big[0]}: `{num(big[1])}`. The smallest is {small[0]}: `{num(small[1])}`.")]


# ----------------------------------------------------------------------------- physics
def _motion(p, facts, _):
    v0, a, t = _n(p.get("v0", 0)), _n(p.get("a", 0)), _n(p.get("t", 5))
    start = (("واقف مكانه، {سرعته|الـ velocity بتاعته} صفر", "It stands still: velocity zero") if v0 == 0 else
             (f"ماشي بـ `{num(v0)} m/s`", f"It starts at `{num(v0)} m/s`"))
    how = ((f"، وكل ثانية {{سرعته|الـ velocity بتاعته}} بتزيد `{num(a)} m/s`.", f". Every second it gets `{num(a)} m/s` faster.") if a > 0 else
           (f"، وكل ثانية بيبطأ `{num(-a)} m/s`.", f". Every second it gets `{num(-a)} m/s` slower.") if a < 0 else ("، وفاضل على نفس {السرعة|velocity}.", " and keeps the same velocity."))
    go = (("بص على العلامات: كل ثانية بيقطع مسافة أكبر من اللي قبلها.", "Look at the marks: every second it covers more than the one before.") if a > 0 else
          ("بص على العلامات: كل ثانية بيقطع مسافة أقل من اللي قبلها.", "Look at the marks: every second it covers less than the one before.") if a < 0 else
          ("بص على العلامات: كل ثانية بيقطع نفس المسافة.", "Look at the marks: every second it covers the same distance."))
    return [(start[0] + how[0], start[1] + how[1]), go,
            (f"بعد `{num(t)} s`: {{السرعة|velocity}} `{num(v0 + a * t)} m/s`، وقطع `{num(v0 * t + a * t * t / 2)} m`.",
             f"After `{num(t)} s`: velocity `{num(v0 + a * t)} m/s`, and it covered `{num(v0 * t + a * t * t / 2)} m`.")]


def _projectile(p, facts, _):
    v, r, g = _n(p["v"]), math.radians(_n(p["angle"])), _n(p.get("g", 9.8))
    h, far = (v * math.sin(r)) ** 2 / 2 / g, v * v * math.sin(2 * r) / g
    return [("الرمية المايلة هي حركتين مع بعض: واحدة لقدام وواحدة لفوق.", "A slanted throw is two moves at once: one forward, one up."),
            ("لقدام ماشية بنفس {السرعة|velocity}، ولفوق {الجاذبية|gravity} بتبطأها لحد ما ترجع تنزل.", "Forward it keeps its velocity. Upward gravity slows it until it falls again."),
            (f"أعلى نقطة `{num(h)} m`، ووقعت على بعد `{num(far)} m`.", f"Its highest point is `{num(h)} m`, and it lands `{num(far)} m` away.")]


def _forces(p, facts, _):
    way = {"right": (1, 0), "left": (-1, 0), "up": (0, 1), "down": (0, -1)}
    fs = [(x["to"], _n(x["size"])) for x in p["forces"] if isinstance(x, dict) and x.get("to") in way][:4]
    fx, fy = (sum(way[t][i] * v for t, v in fs) for i in (0, 1))
    net = math.hypot(fx, fy)
    first = ("كل سهم بيمثل {قوة|force}: اتجاهه هو اتجاهها، وكل ما تكبر السهم يطول.", "Every arrow is a force: it points where the force pushes, and a longer one is stronger.")
    if net < 1e-9:
        return [first, ("اللي عكس بعض لغوا بعض: {محصلة القوى|net force} صفر، فحركته مش بتتغير.", "The opposite ones cancel: the net force is zero, so its motion does not change.")]
    m = _n(p["mass"]) if p.get("mass") else None
    acc = (f"، و{{العجلة|acceleration}} `{num(net / m)} m/s²`", f", and the acceleration `{num(net / m)} m/s²`") if m else ("", "")
    return [first, (f"اللي عكس بعض بنطرحهم: فاضل `{num(net)} N` ناحية الأخضر{acc[0]}.", f"Opposite forces are taken away from each other: `{num(net)} N` is left along the green arrow{acc[1]}.")]


def _vectors(p, facts, _):
    mv = [(_n(x[0]), _n(x[1])) for x in p["moves"] if isinstance(x, list) and len(x) == 2][:4]
    u, out = label(p.get("unit"), 4) or "m", []
    for i, q in enumerate(mv):
        n = f"`{num(math.hypot(*q))} {u}`"
        out.append((f"{'نبدأ ونمشي' if i == 0 else 'وبعدين نمشي'} {n}.", f"{'Start and go' if i == 0 else 'Then go'} {n}."))
    way, straight = num(sum(math.hypot(*q) for q in mv)), num(math.hypot(sum(q[0] for q in mv), sum(q[1] for q in mv)))
    if u in ("m", "km", "cm"):
        out.append((f"{{المسافة|distance}} الطريق كله `{way} {u}`، و{{الإزاحة|displacement}} الخط المستقيم من البداية للنهاية `{straight} {u}`.",
                    f"Distance is the whole way, `{way} {u}`. Displacement is the straight line from start to end, `{straight} {u}`."))
    else:
        out.append((f"{{المحصلة|resultant}} هي السهم من البداية للنهاية: `{straight} {u}`، مش مجموع الأرقام `{way}`.",
                    f"The resultant is the arrow from start to end: `{straight} {u}`, not the plain sum `{way}`."))
    return out


def _wave(p, facts, _):
    lam, amp = num(_n(p.get("wavelength", 2))), num(_n(p.get("amplitude", 1)))
    out = [("{الموجة|wave} بتتحرك لقدام، لكن كل نقطة فيها بتطلع وتنزل في مكانها بس.", "The wave travels forward, but every point only goes up and down in its place."),
           (f"من قمة للقمة اللي بعدها `{lam} m` ده {{الطول الموجي|wavelength}}، وأعلى بُعد عن النص `{amp} m` دي {{السعة|amplitude}}.",
            f"From one crest to the next is the wavelength, `{lam} m`. The height above the middle is the amplitude, `{amp} m`.")]
    if p.get("frequency"):
        f = _n(p["frequency"])
        out.append((f"بتعدي `{num(f)}` موجات في الثانية، كل واحدة `{lam} m`: {{السرعة|speed}} `{num(f * _n(p.get('wavelength', 2)))} m/s`.",
                    f"`{num(f)}` waves pass every second, each `{lam} m` long: speed `{num(f * _n(p.get('wavelength', 2)))} m/s`."))
    return out


def _circuit(p, facts, _):
    V, rs = _n(p["volts"]), [_n(r) for r in p["resistors"]][:3]
    par = p.get("link") == "parallel" and len(rs) > 1
    R = 1 / sum(1 / r for r in rs) if par else sum(rs)
    flow = (("{التيار|current} بيتقسم بين الطرق، واللي {مقاومته|الـ resistance بتاعته} أقل بياخد أكتر.", "The current splits between the paths. The path with less resistance gets more.") if par and len(set(rs)) > 1 else
            ("{التيار|current} بيتقسم بين الطرق بالتساوي.", "The current splits equally between the paths.") if par else
            ("طريق واحد بس، فنفس {التيار|current} بيعدي على كله.", "There is only one path, so the same current passes through everything."))
    total = (("الطرق الكتير بتسهل المرور، يبقى {المقاومة الكلية|total resistance} أقل من أصغر واحدة", "More paths make it easier, so the total is less than the smallest one") if par else
             ("{المقاومات|resistances} ورا بعض بتتجمع", "Resistances one after the other add up")) if len(rs) > 1 else ("نقسم {الجهد|voltage} على {المقاومة|resistance}", "Voltage divided by resistance")
    r = f": `{num(R)} Ω`" if len(rs) > 1 else ""
    return [("البطارية بتزق {الشحنات|charges} في السلك، واللمبة بتقاوم مرورها.", "The battery pushes the charges through the wire, and the lamp resists them."), flow,
            (f"{total[0]}{r}، و{{التيار|current}} `{num(V / R)} A`.", f"{total[1]}{r}, and the current is `{num(V / R)} A`.")]


def _lens(p, facts, _):
    f, u, convex = _n(p["f"]), _n(p["u"]), p.get("type") != "concave"
    F = f if convex else -f
    v = 1 / (1 / F - 1 / u)
    m = abs(v / u)
    size = ("مكبرة", "larger") if m > 1.001 else ("مصغرة", "smaller") if m < 0.999 else ("في نفس الحجم", "the same size")
    kind = ("حقيقية مقلوبة", "real and upside down") if v > 0 else ("تقديرية معتدلة", "virtual and upright")
    return [("السهم الأخضر هو الجسم، و`F` هي {البؤرة|focus}.", "The green arrow is the object, and `F` is the focus."),
            (("شعاع موازي بيتكسر ويعدي من {البؤرة|focus}، وشعاع في النص بيكمل زي ما هو.", "The parallel ray bends through the focus. The ray through the middle goes straight on.") if convex else
             ("شعاع موازي بيتفرق كأنه طالع من {البؤرة|focus}، وشعاع في النص بيكمل زي ما هو.", "The parallel ray spreads as if it came from the focus. The ray through the middle goes straight on.")),
            (f"{'مكان ما اتقابلوا' if v > 0 else 'مكان ما امتدادهم اتقابل'} بتتكون الصورة: {kind[0]} و{size[0]}، على بعد `{num(abs(v))} cm`.",
             f"Where {'they' if v > 0 else 'their dashed lines'} meet is the image: {kind[1]}, {size[1]}, `{num(abs(v))} cm` from the lens.")]


# ----------------------------------------------------------------------------- chemistry and biology
def _atom(p, facts, style):
    z = _z(p.get("element") or p.get("z"))
    sh = _shells(z)
    full = len(sh) and (sh[-1] == 8 or z == 2)
    end = (("آخر مدار مليان، فمش محتاج يتفاعل.", "The last shell is full, so it does not need to react.") if full else
           (f"آخر مدار فيه `{sh[-1]}`: هما دول اللي بيدخلوا في التفاعل.", f"The last shell has `{sh[-1]}`: these are the ones that react."))
    return [(f"{_name(z, style)} عنده `{z}` {{إلكترون|electrons}}: بنملا أقرب مدار {{للنواة|nucleus}} الأول وبعدين اللي بعده.",
             f"{_name(z, style).capitalize()} has `{z}` electrons: the shell nearest the nucleus fills first, then the next."), end]


def _bond(p, facts, style):
    a, b = _z(p["left"]), _z(p["right"])
    va, vb = _shells(a)[-1], _shells(b)[-1]
    A, B = _name(a, style), _name(b, style)
    first = (f"{A} عنده `{va}` في آخر مدار، و{B} عنده `{vb}`.", f"{A.capitalize()} has `{va}` in its last shell, {B} has `{vb}`.")
    if a == b:
        first = (f"كل ذرة من {A} عندها `{va}` في آخر مدار.", f"Each {A} atom has `{va}` in its last shell.")
    if a in (3, 4, 11, 12, 13, 19, 20):
        return [first, (f"{A} بيدي {B} `{va}`، فالاتنين آخر مدار عندهم بيبقى مليان.", f"{A.capitalize()} gives {B} `{va}`, and both end with a full last shell."),
                ("واحد بقى موجب والتاني سالب، والموجب والسالب بيشدوا بعض: دي {رابطة أيونية|ionic bond}.", "One became positive, the other negative, and they attract: an ionic bond.")]
    n = (2 if a == 1 else 8) - va
    return [first, (f"مفيش حد بيدي حد: كل واحد بيشارك بـ `{n}`.", f"Nobody gives anything away: each one shares `{n}`."),
            ("اللي في النص بتوع الاتنين مع بعض، وده اللي ماسكهم: دي {رابطة تساهمية|covalent bond}.", "Those in the middle belong to both, and that holds them: a covalent bond.")]


def _reaction(p, facts, _):
    return [("دي {الجزيئات|molecules} اللي داخلة {التفاعل|reaction}.", "These molecules go into the reaction."),
            ("الروابط القديمة بتتكسر، ونفس {الذرات|atoms} بتمسك في بعض بشكل جديد.", "The old bonds break, and the same atoms join in a new way."),
            ("عد كل نوع: اللي دخل هو اللي خرج. عشان كده لازم نوزن {المعادلة|equation}.", "Count each kind: what went in came out. That is why we balance the equation.")]


def _particles(p, facts, _):
    names = {"solid": ("{الصلب|solid}", "solid"), "liquid": ("{السائل|liquid}", "liquid"), "gas": ("{الغاز|gas}", "gas")}
    how = {"solid": ("مرصوصة جنب بعض وبتترعش في مكانها", "packed together, shaking in their places"), "liquid": ("قريبة من بعض وبتتزحلق على بعض", "close together, sliding past each other"),
           "gas": ("بعيدة عن بعض وبتجري في كل ناحية", "far apart, rushing everywhere")}
    a, b = str(p["from"]).lower(), str(p["to"]).lower()
    hot = "slg".index(b[0]) > "slg".index(a[0])
    return [(f"في {names[a][0]} {{الجزيئات|particles}} {how[a][0]}.", f"In a {names[a][1]} the particles are {how[a][1]}."),
            (("{الحرارة|heat} بتديها طاقة، فبتتحرك أسرع وتبعد عن بعض.", "Heat gives them energy, so they move faster and further apart.") if hot else
             ("بنسحب {الحرارة|heat}، فبتبطأ وتقرب من بعض.", "Heat is taken away, so they slow down and come closer.")),
            (f"بقت {how[b][0]}: ده {names[b][0]}. نفس {{الجزيئات|particles}}، محدش زاد ولا نقص.", f"Now they are {how[b][1]}: a {names[b][1]}. The same particles, none more, none less.")]


def _diffusion(p, facts, _):
    return [("ناحية زحمة وناحية فاضية، وبينهم {غشاء|membrane} بيعدي منه.", "One side is crowded, the other nearly empty, with a membrane they can pass."),
            ("بيروحوا من الزحمة للفاضي لوحدهم، من غير طاقة، لحد ما الناحيتين يتساووا.", "They go from the crowded side to the empty one by themselves, without energy, until both are equal.")]


def _cross(p, facts, _):
    m, f = (re.sub(r"\s", "", str(p[k])) for k in ("mother", "father"))
    big = sum(any(c.isupper() for c in x + y) for x in m for y in f)
    last = ((f"`{big * 25}%` ظاهرة عليهم {{الصفة السائدة|dominant trait}}، و`{100 - big * 25}%` {{المتنحية|recessive trait}}.", f"`{big * 25}%` show the dominant trait, `{100 - big * 25}%` the recessive one.") if 0 < big < 4 else
            ("كلهم ظاهرة عليهم {الصفة السائدة|dominant trait}.", "All of them show the dominant trait.") if big else ("كلهم ظاهرة عليهم {الصفة المتنحية|recessive trait}.", "All of them show the recessive trait."))
    return [("كل واحد من الأبوين بيدي {جين|gene} واحد بس من الاتنين اللي عنده.", "Each parent passes on only one of their two genes."),
            ("كل مربع ابن ممكن: واحد من فوق وواحد من الجنب.", "Every square is a possible child: one from the top, one from the side."), last]


def _orbit(p, facts, _):
    (_, centre), *_rest = _named([p["center"]], 1, 14)
    return [(f"كله بيلف حوالين {centre or 'المركز'}، كل واحد في {{مداره|الـ orbit بتاعه}}.", f"Everything goes round {centre or 'the centre'}, each in its own orbit."),
            ("القريب بيخلص لفته الأول، والبعيد طريقه أطول وبيمشي أبطأ.", "The near one finishes first. The far one has a longer way and moves slower.")]


# ----------------------------------------------------------------------------- scenes told in words: only when the text has no sentence for a step
def from_labels(kind: str, p: dict, style: str) -> list[str]:
    en = style == "en"
    clean = lambda x: _named([x], 1, 44)[0][1]  # noqa: E731
    if kind in ("chain", "cycle"):
        rows = [r[1] for r in _named(p["steps" if kind == "chain" else "stages"], 6, 44)]
        out = [(f"First: {r}." if i == 0 else f"Then: {r}.") if en else (f"أول حاجة: {r}." if i == 0 else f"وبعدها: {r}.") for i, r in enumerate(rows)]
        if kind == "cycle":
            out[-1] += " And it starts again." if en else " وترجع تبدأ من الأول."
        return out
    if kind == "timeline":
        return [f"{label(x[0], 12)}: {label(x[1], 60)}." for x in p["events"] if isinstance(x, list) and len(x) == 2][:5]
    if kind == "tree":
        rows, root = _named(p["branches"], 5, 40), clean(p["root"])
        return [f"{root}: `{len(rows)}` parts." if en else f"{root}: `{len(rows)}` حاجات.", *(f"{r[1]}." for r in rows)]
    if kind == "compare":
        a, b = p["left"], p["right"]
        return [f"{label(a['name'])} and {label(b['name'])}: what is the difference?" if en else f"{label(a['name'])} و{label(b['name'])}: إيه الفرق؟",
                *(f"{label(a['name'])}: {label(x, 60)}. {label(b['name'])}: {label(y, 60)}." for x, y in zip(a["points"][:4], b["points"][:4]))]
    if kind == "sentence":
        rows = [(label(x[0], 16), label(x[1], 30)) for x in p["words"] if isinstance(x, list) and len(x) == 2 and label(x[0])][:7]
        return ["Look at the sentence word by word." if en else "بص على الجملة كلمة كلمة.", *(f"“{w}”: {tag}." if en else f"«{w}»: {tag}." for w, tag in rows if tag)]
    return []


WRITTEN = {"graph", "scale", "numberline", "parts", "rectangle", "triangle", "machine", "bars", "motion", "projectile", "forces", "vectors", "wave", "circuit", "lens",
           "atom", "bond", "reaction", "particles", "diffusion", "cross", "orbit"}
