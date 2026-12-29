"""Animations: every scene can be drawn, its sentences fit, nothing is invented, a choice is made once."""
import json
import re

import pytest

from app.core.exceptions import AIServiceError
from app.data import arabic_facts
from app.services import groq_service
from app.services.animation import build, captions, choose, figures, library, ready, stage
from app.services.docstore import store
from tests.test_api_v2 import api  # noqa: F401

OK = [
 ("graph", {"f":"3t^2+2","from":0,"to":3,"x":"t","y":"v","area":[1,3]}), ("graph", {"f":"x²-4x+3","from":0,"to":5,"tangent":4}), ("graph",{"f":"2sin(x)","from":0,"to":6.28}),
 ("scale", {"a":2,"b":3,"c":11}), ("scale", {"a":3,"b":-2,"c":10}), ("numberline", {"start":-2,"moves":[5,-7]}), ("parts", {"total":8,"take":6}),
 ("rectangle", {"a":1,"b":3,"c":1,"d":2}), ("rectangle", {"a":2,"b":-3,"c":1,"d":5}), ("triangle", {"up":3,"across":4}), ("triangle", {"up":3,"across":4,"show":"sin"}),
 ("machine", {"rule":"2x + 1","inputs":[1,2,5]}), ("bars", {"items":[["Cairo",22],["Giza",9],["Aswan",1.6]],"unit":"M"}),
 ("equation", {"lines":["∫(3t² + 2) dt","= t³ + 2t + C","= (27 + 6) - (1 + 2)","= 30 m"]}), ("motion", {"v0":0,"a":2,"t":5}), ("projectile", {"v":20,"angle":45}),
 ("forces", {"mass":4,"forces":[{"to":"right","size":20,"name":"F"},{"to":"left","size":8,"name":"friction"},{"to":"down","size":40,"name":"W"},{"to":"up","size":40,"name":"R"}]}),
 ("vectors", {"moves":[[4,0],[0,3]],"unit":"m"}), ("wave", {"wavelength":2,"amplitude":0.5,"frequency":5}), ("circuit", {"volts":12,"resistors":[2,4]}),
 ("circuit", {"volts":12,"resistors":[3,6],"link":"parallel"}), ("circuit", {"volts":9,"resistors":[3]}), ("lens", {"f":10,"u":30}), ("lens", {"f":10,"u":5}), ("lens", {"f":10,"u":20,"type":"concave"}),
 ("atom", {"element":"Na"}), ("bond", {"left":"Na","right":"Cl"}), ("bond", {"left":"O","right":"O"}), ("bond", {"left":"Mg","right":"O"}),
 ("reaction", {"left":[["H2",2],["O2",1]],"right":[["H2O",2]]}), ("reaction", {"left":[["CH4",1],["O2",2]],"right":[["CO2",1],["H2O",2]]}),
 ("particles", {"from":"solid","to":"gas"}), ("diffusion", {"name":"O₂","icon":"🫁"}), ("cross", {"mother":"Aa","father":"Aa"}), ("orbit", {"center":"☀️ الشمس","bodies":["☿️ عطارد","🌍 الأرض","🪐 زحل"]}),
 ("cycle", {"stages":["🌊 تبخر","☁️ تكثف","🌧️ مطر","🏞️ جريان"]}), ("chain", {"steps":["☀️ الضوء بيقع على الورقة","🌿 الكلوروفيل بيمسك الطاقة","💧 المية بتتكسر","🍬 الجلوكوز بيتكون"]}),
 ("timeline", {"events":[["1882","الاحتلال البريطاني"],["1919","ثورة سعد زغلول"],["1952","ثورة يوليو"],["1956","تأميم القناة"]]}),
 ("compare", {"left":{"icon":"🍃","name":"البناء الضوئي","points":["بياخد CO₂","بيطلع O₂","بيخزن طاقة"]},"right":{"icon":"🫁","name":"التنفس","points":["بياخد O₂","بيطلع CO₂","بيطلع طاقة"]}}),
 ("tree", {"root":"🔤 أقسام الكلمة","branches":["🏠 اسم","🏃 فعل","🔗 حرف"]}), ("sentence", {"words":[["كان","فعل ناسخ"],["الجوُّ","اسم كان مرفوع"],["جميلًا","خبر كان منصوب"]]}),
 ("sentence", {"words":[["She","subject"],["has","helper"],["finished","past participle"],["her",""],["homework","object"]]})]


@pytest.mark.parametrize("kind,params", OK)
def test_every_scene_draws_itself_and_has_a_sentence_for_every_step(kind, params):
    p = build({"kind": kind, "params": params, "say": []})
    assert p["v"] == 1 and p["items"] and p["d"] > 1 and p["h"] <= 420
    assert [s["t"] for s in p["steps"]] == sorted(s["t"] for s in p["steps"])
    assert "NaN" not in json.dumps(p) and "Infinity" not in json.dumps(p)
    for i in p["items"]:
        for moves in i.get("a", {}).values():
            assert [m[0] for m in moves] == sorted(m[0] for m in moves)
    if kind in captions.WRITTEN:
        made = stage(kind, params)
        for style in ("ar", "ar_pure", "en"):
            say = captions.write(kind, params, made.facts, style)
            assert len(say) == len(made.steps) and all(x and "{" not in x and "|" not in x for x in say), (style, say)


@pytest.mark.parametrize("kind,params", [
    ("nope", {}), ("graph", {"f": "__import__('os')"}), ("graph", {}), ("reaction", {"left": [["H2", 1], ["O2", 1]], "right": [["H2O", 1]]}),
    ("chain", {"steps": ["one"]}), ("chain", {"steps": "abc"}), ("circuit", {"volts": 1e30, "resistors": []}), ("cross", {"mother": "Ab", "father": "x"}),
    ("timeline", {"events": [None, 3]}), ("sentence", {"words": [["a", ""], ["b", ""]]}), ("skill", {"name": "x"}), ("motion", {"v0": "a", "a": None, "t": []})])
def test_nonsense_is_refused(kind, params):
    with pytest.raises(ValueError):
        build({"kind": kind, "params": params, "say": []})


MOTION = "عربية بدأت من السكون بـ acceleration `2 m/s²` لمدة `5 s`. يبقى `v = 2 × 5 = 10 m/s`."


def test_a_choice_must_come_from_the_text():
    ok = lambda text, kind, params, subject="physics", **k: choose.check({"kind": kind, "params": params, **k}, text, "ar", subject)  # noqa: E731
    assert ok(MOTION, "motion", {"v0": 0, "a": 2, "t": 5})["say"]
    with pytest.raises(ValueError, match="not in the text"):
        ok(MOTION, "motion", {"v0": 0, "a": 3, "t": 5})
    text = "الثورة العرابية كانت سنة 1881، وصدر تصريح 28 فبراير سنة 1922 بعد ثورة 1919 بتصريح من بريطانيا."
    with pytest.raises(ValueError):
        ok(text, "timeline", {"events": [["1881", "الثورة العرابية"], ["1956", "تأميم القناة"]]}, "history")
    got = ok(text, "timeline", {"events": [["1881", "الثورة العرابية"], ["1922", "تصريح 28 فبراير"]]}, "history",
             sentences=["جملة من دماغ الذكاء الاصطناعي عن الثورة"])
    assert all("دماغ" not in x for x in got["say"])                                       # only sentences of the text


ANGLES = "الزاويتين المتناظرتين: لو الخطين متوازيين والزاوية اللي فوق 70°، يبقى اللي في نفس المكان تحت 70° برضه.\n`∠1 = 70°`\n`∠2 = ∠1`\n`∠2 = 70°`"


def test_shapes_and_never_a_list_of_equations():
    """When nobody can choose, the figure of this idea comes, with the angle of the text."""
    got = choose.at_hand(ANGLES, "math", "ar")
    assert got["params"] == {"name": "corresponding", "style": "ar", "angle": 70.0}
    p = build(got, deep=True)
    assert p["v"] == 3 and p["kind"] == "parallel" and p["params"]["angle"] == 70 and "`70° = 70°`" in p["say"][1]
    assert choose.at_hand("كلام من غير موضوع", "math", "ar") is None and "equation" not in choose.SCENES
    with pytest.raises(ValueError):
        choose.check({"kind": "equation", "params": {"lines": ["2x = 8", "x = 4"]}}, "`2x = 8` `x = 4`", "ar", "math")
    with pytest.raises(ValueError, match="no flat picture"):      # an app that knows only flat pictures gets none
        build(got)


@pytest.mark.parametrize("kind,params", OK)
def test_three_dimensions_get_the_numbers_worked_out(kind, params):
    p = build({"kind": kind, "params": params, "say": []}, deep=True, style="en")
    json.dumps(p, allow_nan=False)
    assert p["v"] == (1 if kind in ("equation", "cycle", "chain", "timeline", "compare", "tree") else 3)
    if kind == "circuit":
        assert p["params"]["I"] == pytest.approx(p["params"]["volts"] / p["params"]["R"])
    if kind == "reaction":
        assert all(n for n in p["params"]["count"].values())


def test_the_player_is_served_and_only_the_dashboard_may_frame_it(api):  # noqa: F811
    page = api.get("/stage/player")
    assert page.status_code == 200 and page.headers["x-frame-options"] == "SAMEORIGIN" and "no-cache" in page.headers["cache-control"]
    script = page.text.split('src="')[1].split('"')[0]
    got = api.get(script)
    assert got.status_code == 200 and "charset=utf-8" in got.headers["content-type"] and "immutable" in got.headers["cache-control"]
    assert api.get("/health").headers["x-frame-options"] == "DENY" and api.get(script.replace("player.js", "player.html")).status_code == 404


def test_arabic_sentences_are_parsed_by_hand(monkeypatch):
    monkeypatch.setattr(groq_service, "complete", lambda *a, **k: pytest.fail("no AI is needed"))
    got = choose.choose("بص على «قرأتُ الكتابَ قراءةً»: كلمة قراءةً جاية من الفعل نفسه.", subject="arabic", style="ar_pure")
    assert got["kind"] == "sentence" and got["params"]["words"][2] == ["قراءةً", "مفعول مطلق منصوب"]
    whole = choose._bare(" ".join(arabic_facts.FACTS.values()))
    for x in arabic_facts.PARSED:
        text = " ".join(w for w, _ in x).replace("و النيل", "والنيل")
        assert choose._bare(text) in whole, text
        build(choose.from_sheet(f"مثال: {text}."))


STYLES = ("ar", "ar_pure", "en")


@pytest.mark.parametrize("name", list(ready.shelf()))
def test_every_film_made_by_hand_plays_as_it_was_written(name):
    """Every order can be carried out, every shot has its sentence, in every language."""
    for style in STYLES:
        spec = ready.spec(name, style)
        assert not any(re.search(r"(?<!\S)(\S*ـ) \1", x) for x in spec["say"])         # the الـ is said once
        if ready.shelf()[name]["figure"]:
            p = build({"kind": "ready", "params": {"name": name, "style": style}}, deep=True)
            assert p["v"] == 3 and p["kind"] in figures.GEOMETRY | {"pythagoras", "trig"} | set(figures.CALCULATED)
            assert p["say"] and all(x and not set("{}|$") & set(x) for x in p["say"])
            if style == "en" and ready.shelf()[name]["shelf"] != "grammar":      # Arabic grammar is about Arabic words
                assert not any("\u0600" <= c <= "\u06ff" for x in p["say"] for c in x)
            if spec["kind"] != "film":
                continue
        made = stage("film", spec["params"], spec["say"])
        assert not made.facts["missed"], made.facts["missed"]
        assert len(made.steps) == len(spec["say"]) >= 2 and all(x["say"] and not set("{}|") & set(x["say"]) for x in made.steps)
        p = build({"kind": "ready", "params": {"name": name, "style": style}})
        assert 8 < p["d"] < 32 and "NaN" not in json.dumps(p)
        if style == "en":
            assert not any("\u0600" <= c <= "\u06ff" for x in p["items"] for c in str(x.get("t", "")) + str(x.get("s", "")))
            assert not any("\u0600" <= c <= "\u06ff" for x in p["steps"] for c in x["say"])


def test_a_film_that_is_ready_is_found_by_the_words_of_the_text():
    text = "في البناء الضوئي الكلوروفيل بيمسك طاقة الشمس."
    assert ready.candidates(text, "biology", choose._bare)[0] == ("photosynthesis", 2)
    assert ready.candidates(text, "history", choose._bare) == [] and ready.candidates(text, "arabic", choose._bare) == []
    assert "newton2" in ready.others("physics") and "newton2" not in ready.others("physics", ["newton2"]) and "campaign" not in ready.others("physics")
    with pytest.raises(ValueError, match="no such film"):
        build({"kind": "ready", "params": {"name": "nope"}})


def test_the_ready_film_is_taken_and_not_twice_on_one_day(api, monkeypatch):  # noqa: F811
    prompts = []

    def fake(prompt, **k):
        prompts.append(prompt)
        return json.dumps({"idea": "x", "take": "photosynthesis" if "- [photosynthesis]" in prompt else "none"}), "m"
    monkeypatch.setattr(groq_service, "complete", fake)
    ask = lambda text: api.post("/api/v1/visuals", json={"text": text, "subject": "biology"}).json()["animation"]  # noqa: E731
    text = "في البناء الضوئي الكلوروفيل بيمسك طاقة الشمس ويعمل منها غذاء للنبات."
    assert len(ask(text)["steps"]) == 3 and len(prompts) == 1                # one small question, nothing directed
    assert ask(text + " وده بيحصل في الورقة.") is None and "- [photosynthesis]" not in prompts[-1]

    def down(*a, **k):
        raise AIServiceError("busy")
    monkeypatch.setattr(groq_service, "complete", down)
    full = "في البناء الضوئي (photosynthesis) الكلوروفيل بيمسك طاقة الشمس."
    assert choose.choose(full, subject="biology", style="ar")["params"]["name"] == "photosynthesis"    # nobody can be asked: the words are clear


def test_a_film_directed_by_the_ai_goes_on_without_what_cannot_be_drawn():
    shot = {"place": "street", "put": {"a": {"is": "money", "at": [2, 5]}, "b": {"is": "a big idea", "at": [5, 5]}, "c": {"is": "🏠", "at": [8, 5]}},
            "do": [{"who": "a", "does": "go", "to": ["by", "c"]}, {"who": "c", "does": "glow"}, {"who": "b", "does": "jump"}]}
    made = stage("film", {"shots": [shot, {**shot, "place": "home"}]})
    assert any("a big idea" in x for x in made.facts["missed"]) and any(i.v.get("t") == "💰" if hasattr(i, "v") else True for i in made.items)
    with pytest.raises(ValueError):
        stage("film", {"shots": [{"put": {"a": {"is": "words"}}, "do": [{"who": "a", "does": "go"}]}] * 2})


def test_an_animation_is_chosen_once_and_kept(api, monkeypatch):  # noqa: F811
    asked = []

    def fake(prompt, **k):
        asked.append(prompt)
        if '"take": ' in prompt and "[name]" in prompt:
            return json.dumps({"idea": "x", "take": "exact"}), "m"
        return json.dumps({"idea": "x", "kind": "motion", "params": {"v0": 0, "a": 2, "t": 5}, "sentences": []}), "m"
    monkeypatch.setattr(groq_service, "complete", fake)
    ask = lambda text=MOTION: api.post("/api/v1/visuals", json={"text": text, "subject": "physics"})  # noqa: E731
    a = ask()
    assert a.status_code == 200 and a.json()["animation"]["steps"][0]["say"]
    assert ask().json() == a.json() and len(asked) == 2
    kept = store.list("users/u1/visuals")
    assert len(kept) == 1 and MOTION[:20] not in json.dumps(kept, ensure_ascii=False, default=str)      # the text itself is not stored
    assert ask("أهلا").json()["animation"] is None and len(asked) == 2
    monkeypatch.setattr(library, "PER_DAY", 1)
    assert ask(MOTION + " تاني").json()["animation"] and len(asked) == 2                 # enough for today: a film by hand that fits, nobody is asked


def test_nobody_free_to_choose_is_not_remembered(api, monkeypatch):  # noqa: F811
    def down(*a, **k):
        raise AIServiceError("busy")
    monkeypatch.setattr(groq_service, "complete", down)
    api.post("/api/v1/visuals", json={"text": MOTION, "subject": "physics"})
    assert not store.list("users/u1/visuals")


def test_a_clear_text_needs_no_ai_and_a_tired_ai_still_gives_a_film(monkeypatch):
    from app.core.exceptions import AIServiceError
    from app.services.animation import choose, ready

    def down(*a, **k):
        raise AIServiceError("no more today")
    monkeypatch.setattr(choose, "_way", down)
    keys = next(iter(f["keys"] for n, f in ready.shelf().items() if n == "transistor"))
    text = " ".join(" ".join(k) if not isinstance(k, str) else k for k in keys)
    assert choose.choose(text, subject="physics", style="ar")["params"]["name"] == "transistor"
    with pytest.raises(AIServiceError):
        choose.choose("صباح الخير يا شباب", subject="physics", style="ar")


def test_books_stop_when_the_questions_of_the_day_are_used(monkeypatch):
    from types import SimpleNamespace

    from app.services import ai_budget
    from app.services.docstore import now_utc

    def asked(n):
        rows = [{"hour": now_utc().strftime("%Y%m%d%H"), "vision": 10, "asks": n}]
        monkeypatch.setattr(ai_budget, "store", SimpleNamespace(list=lambda path, **k: [] if path == "paper_queue" else rows))
    asked(99)
    assert not ai_budget.room_for_books()
    asked(1)
    assert ai_budget.room_for_books(night=True)
