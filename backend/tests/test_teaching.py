"""The board (solved and checked) and the teacher who talks through it."""
import json

import pytest

from app.core.exceptions import AIServiceError
from app.data import model_lesson
from app.services import groq_service, teaching

NOTHING = '{"fixes": []}'
ASK = {"subject": "Math", "level": "secondary year_3", "question": {"question": "q"}, "paper": ["1. v = 3t"], "language": "English"}


@pytest.fixture
def ai(monkeypatch):
    """Answers in order; keeps what was asked."""
    answers, asked = [], []

    def complete(prompt, **kw):
        asked.append((prompt, kw))
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a, "m"
    monkeypatch.setattr(groq_service, "complete", complete)
    return answers, asked


def test_the_model_lesson_is_complete_in_every_style(ai):
    answers, asked = ai
    for lang, talk in model_lesson.TALK.items():
        answers[:] = [json.dumps(model_lesson.BOARD, ensure_ascii=False), talk, NOTHING]
        board = teaching.make_board(**ASK)
        assert "1. v = 3t" in asked[0][0]
        e, best = teaching.teach(board, subject="Math", lang=lang)
        assert best == (board["best"] and True)
        assert len(e["steps"]) == len(model_lesson.BOARD["board"]) and len(e["how"]) == 2
        assert e["steps"][1].startswith("`s = ∫₁³ (3t² + 2) dt`\n") and e["answer"].startswith("`s = 30 m`\n")
        assert e["how"][0].startswith("**") and e["how"][0].endswith("`= 2t⁴`")
        assert teaching.right_words(talk, lang, "Math")


def test_the_board_is_cleaned(ai):
    raw = {**model_lesson.BOARD, "rule": r"$s = \int_{a}^{b} v dt$", "answer": "`30 m`",
           "skills": [{"name": "integrate", "rule": "", "lines": ["v(t)=3t^2+2"]}, "broken"]}
    ai[0][:] = [json.dumps(raw)]
    b = teaching.make_board(**ASK)
    assert b["rule"] == "s = ∫ₐᵇ v dt" and b["answer"] == "30 m"
    assert b["skills"] == [{"name": "integrate", "rule": "", "lines": []}]       # its "example" was the question itself
    ai[0][:] = [json.dumps({"board": []})]
    with pytest.raises(ValueError):
        teaching.make_board(**ASK)


def test_a_bad_talk_goes_to_the_next_teacher(ai):
    answers, asked = ai
    answers[:] = [json.dumps(model_lesson.BOARD)]
    board = teaching.make_board(**ASK)
    good = model_lesson.TALK["ar"]
    answers[:] = [AIServiceError("busy"), good.split("@step 8")[0], good, NOTHING]       # no answer, a step missing, good
    assert teaching.teach(board, subject="رياضيات", lang="ar")[0]["wrong"].startswith("إنت كتبت")
    assert len({kw["models"][0] for _, kw in asked[1:4]}) == 2
    answers[:] = [good.replace("نعمل integration", "تintegrate"), good, NOTHING]   # letters stuck together
    assert "تintegrate" not in json.dumps(teaching.teach(board, subject="Math", lang="ar"), ensure_ascii=False)
    answers[:] = [AIServiceError(x) for x in "abcd"]
    with pytest.raises(AIServiceError):
        teaching.teach(board, subject="Math", lang="ar")


def test_arabic_terms_never_reach_a_language_school(ai):
    answers, _ = ai
    answers[:] = [json.dumps(model_lesson.BOARD)]
    board = teaching.make_board(**ASK)
    answers[:] = [model_lesson.TALK["ar"].replace("كل حتة صغيرة", "كل الإزاحات الصغيرة"), NOTHING]
    e, _ = teaching.teach(board, subject="Math", lang="ar")
    assert "إزاح" not in json.dumps(e, ensure_ascii=False) and "الـ displacements" in e["idea"]


def test_a_board_line_is_not_said_twice():
    assert teaching._once("نجمع الحتتين: `r = t³ + C`. تمام", "r = t³+C") == "نجمع الحتتين. تمام"
    assert teaching._once("`s = 0 m`. يعني رجع", "s = 0 m") == "يعني رجع"
    assert teaching._once("ناخد `t³` و: `2 + 2`.", "r = t³") == "ناخد `t³` و: `2 + 2`."


def test_the_words_do_not_repeat_the_board_and_stay_readable():
    e = {"steps": ["`2·6² - 16·6 = 72 - 96 = -24`\nنحط الـ t الأعلى (6): `2·6² - 16·6 = 2·36 - 96 = -24`.",
                   "`v < 0, so |v| = 4t - 16`\nالإشارة بتتقلب. يبقى `|v| = 4t - 16`."],
         "how": ["إزاي ندمج ثابت؟ بنخلي الـ t جنبه: `∫ c dt = ct`. مثال: `∫ 7 dt = 7t`.\n`∫ c dt = ct`\n`∫ 7 dt = 7t`"],
         "idea": "بص على `t³`: الـ 3 بقت 4.", "answer": "`6 m (c)`\n`s = 6 m`. يعني مشى 6 متر.", "n": 1}
    out = teaching.readable(e, "ar")
    assert out["steps"] == ["`2·6² - 16·6 = 72 - 96 = -24`\nنحط الـ t الأعلى (6).", "`v < 0, so |v| = 4t - 16`\nالإشارة بتتقلب."]
    assert out["how"] == ["إزاي نعمل integration لـ ثابت؟ بنخلي الـ t جنبه.\n`∫ c dt = ct`\n`∫ 7 dt = 7t`"]
    assert out["idea"] == e["idea"] and out["answer"] == "`6 m (c)`\nيعني مشى 6 متر." and out["n"] == 1
    assert teaching.readable(out, "ar") == out                                   # once is enough
    assert "نكامل الحد" in teaching.readable({"a": "`∫ t dt`\nندمج الحد الأول."}, "ar_pure")["a"]
    for talk in model_lesson.TALK.values():                                      # a good talk loses nothing
        assert teaching._slim(talk) == talk


def test_photos_come_before_explanations(monkeypatch):
    from app.core.config import get_settings
    from app.services import ai_budget
    from app.services.docstore import MemoryStore, store
    monkeypatch.setattr(store, "backend", MemoryStore())
    best = get_settings().GROQ_VISION_MODEL

    class Answer:
        class usage:
            total_tokens = 30_000
    assert teaching.talkers()[0][0] == best
    ai_budget.used("openai/gpt-oss-120b", Answer)           # another model has its own limit
    ai_budget.used(best, object())
    for _ in range(2):
        assert ai_budget.room_to_talk()
        ai_budget.used(best, Answer)
    assert ai_budget.room_to_talk()                          # 60 of 70 thousand
    ai_budget.used(best, Answer)
    assert not ai_budget.room_to_talk() and all(m != best for m, _ in teaching.talkers())
    assert teaching.retell("نص طويل " * 60, subject="Physics", lang="ar") == "نص طويل " * 60
    monkeypatch.setattr(get_settings(), "VISION_TOKENS_PER_DAY", 0)      # a paid plan
    assert ai_budget.room_to_talk()
    monkeypatch.setattr(get_settings(), "VISION_TOKENS_PER_DAY", 10 ** 9)
    assert ai_budget.room_to_talk()
    store.set("paper_queue/p1", {"uid": "u", "at": 1})                   # a photo is waiting right now
    assert not ai_budget.room_to_talk()


def test_history_is_taught_in_arabic_and_points_are_not_formulas():
    assert teaching.board_language("ar", "التاريخ") == teaching.board_language("ar_pure", "Physics") == "Arabic"
    assert teaching.board_language("ar", "Physics") == teaching.board_language("en", "Physics") == "English"
    assert teaching._shown("no light, so no photosynthesis") == "**no light, so no photosynthesis**"
    assert teaching._shown("a = 5 m/s²") == "`a = 5 m/s²`" and teaching._shown("6CO₂ + 6H₂O → C₆H₁₂O₆") == "`6CO₂ + 6H₂O → C₆H₁₂O₆`"


def test_retelling_never_changes_the_mathematics(ai):
    answers, asked = ai
    notes = "**الـ force**: " + "القانون هو `F = m a` والـ mass بـ 5 kg. " * 8
    good = "بص يا سيدي، " + "القانون بسيط: `F = m a`، والـ mass هنا 5 kg. " * 8
    for answer, want in ((good, good.strip()), (good + "`F = 9 m`", notes), (good.replace("5", "7"), notes), ("قصير", notes), (AIServiceError("x"), notes)):
        answers[:] = [answer]
        assert teaching.retell(notes, subject="Physics", lang="ar") == want
    asked.clear()
    assert teaching.retell(notes, subject="Physics", lang="en") == notes and teaching.retell("قصير", subject="x", lang="ar") == "قصير" and not asked


def test_a_wrong_sentence_is_corrected_and_the_best_teacher_is_waited_for(ai, monkeypatch):
    answers, asked = ai
    slept = []
    monkeypatch.setattr(teaching.time, "sleep", slept.append)
    answers[:] = [json.dumps(model_lesson.BOARD)]
    board = teaching.make_board(**ASK)
    busy = AIServiceError("limit")
    busy.kind, busy.wait = "limit", 4.0
    bad = model_lesson.TALK["ar"].replace("بـ 27، مش 9", "بـ 28، مش 9")
    fix = {"key": "step6", "find": "بـ 28، مش 9", "put": "بـ 27، مش 9"}
    answers[:] = [busy, bad, json.dumps({"fixes": [fix, {"key": "step6", "find": "not there", "put": "x"}, {"key": "nope"}, 3]}, ensure_ascii=False)]
    e, _ = teaching.teach(board, subject="Math", lang="ar")
    assert slept == [4.0] and "بـ 27، مش 9" in e["steps"][5] and "28" not in e["steps"][5]
    busy.wait = 40.0                                       # the next one answers at once, but nobody could check it: a draft
    answers[:] = [busy, model_lesson.TALK["ar"], "no json"]
    assert teaching.teach(board, subject="Math", lang="ar")[1] is False and slept == [4.0]
    answers[:] = [busy, AIServiceError("used up"), busy, model_lesson.TALK["ar"], NOTHING]
    teaching.teach(board, subject="Math", lang="ar")       # better to wait for the good teacher than to take the small one
    assert slept == [4.0, 40.0]
