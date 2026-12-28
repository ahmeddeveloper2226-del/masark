"""Animations: every scene can be drawn, its sentences fit, nothing is invented, a choice is made once."""
import json

import pytest

from app.core.exceptions import AIServiceError
from app.data import arabic_facts
from app.services import groq_service
from app.services.animation import build, captions, choose, library, stage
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
 ("sentence", {"words":[["She","subject"],["has","helper"],["finished","past participle"],["her",""],["homework","object"]]}),
 *[("skill", {"name":n}) for n in ("hook","simplify","analogy","story","question","scaffold")]]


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


def test_the_board_becomes_an_animation_when_nobody_can_choose():
    got = choose.from_board("نحل المعادلة.\n`2x + 3 = 11`\nنطرح 3 من الناحيتين.\n`2x = 8`\nنقسم على 2.\n`x = 4`\nده الحل.")
    assert got["params"]["lines"] == ["2x + 3 = 11", "2x = 8", "x = 4"] and got["say"][0].startswith("نطرح")
    assert choose.from_board("كلام من غير خطوات") is None


def test_numbered_steps_become_an_animation():
    got = choose.from_steps("إزاي نحل؟\n1. **نكتب المعطيات**: كل رقم ومعاه وحدته.\n2. **نختار القانون**: اللي فيه المطلوب.\n3. نعوض ونحسب الناتج بالوحدة. وبعدين نراجع.")
    assert got["params"]["steps"] == ["نكتب المعطيات", "نختار القانون", "نعوض ونحسب الناتج بالوحدة"] and got["say"][0] == "كل رقم ومعاه وحدته."
    assert choose.from_steps("1. واحد\n2. اتنين") is None
    with pytest.raises(ValueError, match="no chain"):
        choose.check({"kind": "chain", "params": {"steps": ["نكتب", "نحل"]}}, "نكتب وبعدين نحل", "ar", "math")


def test_arabic_sentences_are_parsed_by_hand(monkeypatch):
    monkeypatch.setattr(groq_service, "complete", lambda *a, **k: pytest.fail("no AI is needed"))
    got = choose.choose("بص على «قرأتُ الكتابَ قراءةً»: كلمة قراءةً جاية من الفعل نفسه.", subject="arabic", style="ar_pure")
    assert got["kind"] == "sentence" and got["params"]["words"][2] == ["قراءةً", "مفعول مطلق منصوب"]
    whole = choose._bare(" ".join(arabic_facts.FACTS.values()))
    for x in arabic_facts.PARSED:
        text = " ".join(w for w, _ in x).replace("و النيل", "والنيل")
        assert choose._bare(text) in whole, text
        build(choose.from_sheet(f"مثال: {text}."))


def test_an_animation_is_chosen_once_and_kept(api, monkeypatch):  # noqa: F811
    asked = []

    def fake(prompt, **k):
        asked.append(prompt)
        return json.dumps({"idea": "x", "kind": "motion", "params": {"v0": 0, "a": 2, "t": 5}, "sentences": []}), "m"
    monkeypatch.setattr(groq_service, "complete", fake)
    ask = lambda text=MOTION: api.post("/api/v1/visuals", json={"text": text, "subject": "physics"})  # noqa: E731
    a = ask()
    assert a.status_code == 200 and a.json()["animation"]["steps"][0]["say"]
    assert ask().json() == a.json() and len(asked) == 1
    kept = store.list("users/u1/visuals")
    assert len(kept) == 1 and MOTION[:20] not in json.dumps(kept, ensure_ascii=False, default=str)      # the text itself is not stored
    assert ask("أهلا").json()["animation"] is None and len(asked) == 1
    monkeypatch.setattr(library, "PER_DAY", 1)
    assert ask(MOTION + " تاني").json()["animation"] is None and len(asked) == 1                         # enough for today


def test_nobody_free_to_choose_is_not_remembered(api, monkeypatch):  # noqa: F811
    def down(*a, **k):
        raise AIServiceError("busy")
    monkeypatch.setattr(groq_service, "complete", down)
    assert api.post("/api/v1/visuals", json={"text": MOTION, "subject": "physics"}).json()["animation"] is None
    assert not store.list("users/u1/visuals")
