"""Lessons from zero (written once, read by everybody, while they grow), the teacher's own topics and book pages."""
import json
import re
from datetime import timedelta

import pytest

from app.core.exceptions import AIServiceError
from app.services import ai_budget, ai_tasks, curriculum, egyptian_books, groq_service, lesson, lesson_library, teaching, topic_finder, training, vision
from app.services.docstore import now_utc, store
from tests.test_api_v2 import api  # noqa: F401
from tests.test_learning_community import world  # noqa: F401
from tests.test_study_help import help_, jpg  # noqa: F401
from tests.test_teacher_platform import OHM, P, as_user, join, ok, school  # noqa: F401

QS = [{"level": lv, "q": f"L{lv}-{k}", "answer": "model", "hint": "h"} for lv in (1, 2, 3) for k in (1, 2)]


def plan(first: int, lines: int = 2) -> dict:
    return {"parts": [{"title": f"Why {n}?", "say": f"The idea {n}.", "lines": [{"line": f"{n} + {i} = {n + i}", "why": "we add"} for i in range(1, lines + 1)],
                       "ask": f"{n} + 1?", "answer": f"{n + 1}"} for n in range(first, first + 4)]}


def talk(prompt: str) -> str:
    """What the talker says about the parts it was given: every heading the prompt asks for."""
    out = []
    for part in re.split(r"^PART ", prompt.split("THE LESSON (")[1], flags=re.M)[1:]:
        n = part.split(":")[0]
        out.append(f"@part {n} ليه الجزء {n}؟\nبص، دي الفكرة رقم {n} بكلام بسيط جدا. شوف المثال ده معايا.")
        out += [f"@line {i} جمعنا الرقمين مع بعض وشفنا الناتج بيطلع كام." for i in re.findall(r"^LINE (\d+)", part, flags=re.M)]
        if "TRY:" in part:
            out.append("@try طب لو زودنا واحد كمان يبقى كام؟\n@answer بيزيد واحد عشان جمعنا واحد.")
    return "\n".join(out)


@pytest.fixture()
def writer(monkeypatch):
    """The AI that plans, talks and asks. -> the prompts it got."""
    prompts = []

    def complete(prompt, **k):
        prompts.append(prompt)
        if "Write the fact sheet" in prompt:
            return "FACT: the current grows with the voltage", "m"
        if "strictest examiner" in prompt:
            return json.dumps({"fixes": [{"key": "1.line1", "put": "1 + 1 = 2"}, {"key": "9.say", "put": "x"}, 4]}), "m"
        if "WRITE 7 PARTS" in prompt:
            return "\n".join(f"## {n}. ليه الجزء {n}؟\nبص، دي الفكرة رقم {n} بكلام بسيط.\n`{n} + 1 = {n + 1}`\nجمعنا الرقمين." for n in range(1, 8)), "m"
        if "WRITE THESE PARTS NOW" in prompt:
            return json.dumps(plan(1 if "1. why anybody" in prompt else 5)), "m"
        if "Plan how a teacher explains the SAME thing again" in prompt:
            return json.dumps({"parts": plan(1)["parts"][:1]}), "m"
        if "THE LESSON (" in prompt:
            return talk(prompt), "m"
        if "Grade one answer" in prompt:
            return json.dumps({"verdict": "correct", "mistake": None, "feedback": "f"}), "m"
        return json.dumps({"lesson": "- lesson", "questions": QS}), "m"
    monkeypatch.setattr(groq_service, "complete", complete)
    monkeypatch.setattr(teaching, "proofread", lambda board, said, *a, **k: said)
    monkeypatch.setattr(ai_budget, "room_to_talk", lambda: True)
    return prompts


ARGS = {"subject": "Physics", "slug": "physics", "level": "secondary year_1", "topic": "Ohm's law", "lang": "ar"}


# ----------------------------------------------------------------------------- the lesson
def test_a_lesson_grows_part_by_part_and_its_formulas_come_from_the_plan(writer):
    seen = []
    parts, best = lesson.write(**ARGS, page="TOPIC: circuits", ready=lambda p: seen.append(len(p)))
    assert len(parts) == 8 and best and seen == sorted(seen) and seen[0] < 8 and seen[-1] == 8
    assert "`1 + 1 = 2`\nجمعنا" in parts[0]["text"] and "`1 + 2 = 3`\nجمعنا" in parts[0]["text"] and parts[0]["ask"] and parts[0]["answer"]
    first = next(p for p in writer if "WRITE THESE PARTS NOW" in p)
    assert "TOPIC: circuits" in first and "EGYPTIAN STUDY BOOKS" in first and "FACT: the current grows" in first
    assert lesson.as_text(parts).startswith("**ليه الجزء 1؟**")


def test_without_its_check_there_is_no_lesson(writer, monkeypatch):
    good = groq_service.complete

    def complete(prompt, **k):
        if "strictest examiner" in prompt:
            raise AIServiceError("limit")
        return good(prompt, **k)
    monkeypatch.setattr(groq_service, "complete", complete)
    with pytest.raises(AIServiceError):
        lesson.write(**ARGS)


def test_a_long_part_is_told_in_pieces_and_put_together_again():
    long = {"title": "t", "say": "s", "lines": [{"line": str(i), "why": ""} for i in range(9)], "ask": "q", "answer": "a"}
    pieces = [p for g in lesson._pieces([long]) for p in g]
    assert [len(p["lines"]) for p in pieces] == [4, 5] and [bool(p["say"]) for p in pieces] == [True, False]
    assert [p["ask"] for p in pieces] == ["", "q"]


def test_an_english_title_in_an_arabic_lesson_is_not_taken():
    parts = [{"title": "T", "say": "s", "lines": [], "ask": "", "answer": ""}]
    assert not lesson._complete(parts, 1, {"title1": "Why do I need this?", "part1": "بص"}, "ar")
    assert lesson._complete(parts, 1, {"title1": "ليه محتاج ده؟", "part1": "بص"}, "ar")


def test_telegram_lines_become_paragraphs():
    assert lesson._flow("واحد.\nاتنين.\nتلاتة.\nاربعة.\n- نقطة") == "واحد. اتنين. تلاتة.\nاربعة.\n- نقطة"


def test_plan_lines_are_cleaned():
    got = lesson._read_plan({"parts": [{"title": "t", "say": "s", "lines": [{"line": "Given: v(t) = ∫0² 3t dt", "why": ""}, 5]}, "x"]})
    assert got[0]["lines"][0]["line"] == "v(t) = ∫₀² 3t dt"


# ----------------------------------------------------------------------------- live sessions
def test_one_lesson_serves_every_student_and_the_questions_are_their_own(school, writer):  # noqa: F811
    ok(join(school), 201), ok(join(school, "u2"), 201)
    as_user(school, "t1")
    t = ok(school.post(f"{P}/teacher/classes/{school.cls}/sessions", json={"topic_id": OHM, "type": "explain", "page": "IDEAS: V = I R"}), 201)["id"]
    plans = lambda: sum("WRITE THESE PARTS NOW" in p for p in writer)  # noqa: E731
    made = plans()
    assert made == 2 * len(store.list("lessons")) and any("IDEAS: V = I R" in p for p in writer)                                   # ready before anybody opened it
    for who in ("u1", "u2"):
        as_user(school, who)
        ok(school.post(f"{P}/ai-sessions/{t}/start?live=true"))
        x = ok(school.post(f"{P}/ai-sessions/{t}/start?live=true"))                         # opened again: the same session
        assert len(x["parts"]) == 8 and x["lesson_state"] == x["questions_state"] == "ready" and len(x["questions"]) == 1
    assert plans() == made
    x = ok(school.get(f"{P}/training/{x['id']}"))
    assert x["lesson"].startswith("**") and store.get(f"users/u2/training/{x['id']}")["parts"]   # kept with the session
    for i in range(4):
        x = ok(school.post(f"{P}/training/{x['id']}/answer", json={"index": i, "answer": "a"}))
    assert x["status"] == "done" and len(x["parts"]) == 8
    as_user(school, "t1")
    ok(school.delete(f"{P}/teacher/sessions/{t}"))
    assert not store.list("lessons")


def test_a_part_is_explained_again_once(school, writer):  # noqa: F811
    ok(join(school), 201)
    as_user(school, "t1")
    t = ok(school.post(f"{P}/teacher/classes/{school.cls}/sessions", json={"topic_id": OHM, "type": "explain"}), 201)["id"]
    assert store.list("lessons")[0]["id"].startswith(OHM)                                   # nothing special about it: shared by everybody
    as_user(school, "u1")
    sid = ok(school.post(f"{P}/ai-sessions/{t}/start?live=true"))["id"]
    a = ok(school.post(f"{P}/training/{sid}/simpler", json={"part": 2}))
    n = len(writer)
    assert ok(school.post(f"{P}/training/{sid}/simpler", json={"part": 2})) == a and len(writer) == n
    assert ok(school.get(f"{P}/training/{sid}"))["parts"][2]["simpler"] == a["text"]
    assert school.post(f"{P}/training/{sid}/simpler", json={"part": 9}).status_code == 404


def test_older_apps_still_get_everything_at_once(school, writer):  # noqa: F811
    ok(join(school), 201)
    as_user(school, "t1")
    t = ok(school.post(f"{P}/teacher/classes/{school.cls}/sessions", json={"topic_id": OHM, "type": "explain"}), 201)["id"]
    as_user(school, "u1")
    x = ok(school.post(f"{P}/ai-sessions/{t}/start"))
    assert x["lesson"] == "- lesson" and x["questions"] and x["parts"] == []


def test_lessons_from_zero_are_switched_on_per_subject(school, writer, monkeypatch):  # noqa: F811
    ok(join(school), 201)
    monkeypatch.setattr(lesson_library, "teaches", lambda slug: slug == "math")
    as_user(school, "t1")
    t = ok(school.post(f"{P}/teacher/classes/{school.cls}/sessions", json={"topic_id": OHM, "type": "explain"}), 201)["id"]
    assert len(store.list("lessons")) and not store.list("lessons")[0]["long"]
    as_user(school, "u1")
    n = len(writer)
    x = ok(school.post(f"{P}/ai-sessions/{t}/start?live=true"))
    assert len(x["parts"]) == 7 and x["parts"][0]["title"] == "ليه الجزء 1؟" and x["lesson_state"] == "ready" and x["questions"]
    assert not any("WRITE 7 PARTS" in p for p in writer[n:])          # the short way: written once too, for everybody
    monkeypatch.setattr(lesson_library, "teaches", lambda slug: True)   # somebody read the long ones and switched them on
    path = lesson_library.shared_path(OHM, "ar", "secondary year_1")
    lesson_library.ensure(path, ARGS)
    assert len(lesson_library.read(path)["parts"]) == 8


def test_what_failed_is_taken_up_again(school, writer, monkeypatch):  # noqa: F811
    ok(join(school), 201)
    as_user(school, "t1")
    t = ok(school.post(f"{P}/teacher/classes/{school.cls}/sessions", json={"topic_id": OHM, "type": "practice"}), 201)["id"]
    store.set(f"ai_tasks/{t}", {"type": "explain"}, merge=True)
    good = groq_service.complete

    def down(*a, **k):
        raise AIServiceError("no")
    monkeypatch.setattr(groq_service, "complete", down)
    as_user(school, "u1")
    x = ok(school.post(f"{P}/ai-sessions/{t}/start?live=true"))
    assert x["lesson_state"] == x["questions_state"] == "failed" and x["questions"] == []
    assert school.post(f"{P}/training/{x['id']}/answer", json={"index": 0, "answer": "a"}).status_code == 409
    monkeypatch.setattr(groq_service, "complete", good)
    x = ok(school.post(f"{P}/ai-sessions/{t}/start?live=true"))
    assert x["lesson_state"] == x["questions_state"] == "ready" and len(x["parts"]) == 8


def test_a_lesson_cut_off_by_a_restart_counts_as_failed_and_a_second_rate_one_is_written_again(writer):
    path = lesson_library.shared_path(OHM, "ar", "secondary year_1")
    store.set(path, {"state": "writing", "parts": [{"title": "t"}], "version": lesson_library.VERSION, "updated_at": now_utc() - timedelta(minutes=9)})
    assert lesson_library.read(path)["state"] == "failed"
    store.set(path, {"state": "ready", "best": False, "parts": [], "version": lesson_library.VERSION, "updated_at": now_utc() - timedelta(days=1)})
    lesson_library.ensure(path, ARGS)
    assert store.get(path)["best"] and len(lesson_library.read(path)["parts"]) == 8
    n = len(writer)
    lesson_library.ensure(path, ARGS)
    assert len(writer) == n


# ----------------------------------------------------------------------------- the teacher's own topic
def says(monkeypatch, reply):
    prompts = []

    def complete(prompt, **k):
        prompts.append(prompt)
        if isinstance(reply, Exception):
            raise reply
        return json.dumps(reply), "m"
    monkeypatch.setattr(groq_service, "complete", complete)
    return prompts


def test_a_topic_in_the_teachers_words(school, monkeypatch):  # noqa: F811
    url = f"{P}/teacher/classes/{school.cls}/topics"
    as_user(school, "t1")
    ohm = curriculum.suggest("physics", "قانون أوم", 1, "secondary:year_3")[0]
    prompts = says(monkeypatch, {"found": "list", "id": ohm})
    got = ok(school.post(url, json={"text": "قانون اوم"}))
    assert got["found"] == "list" and got["topic"]["id"] == ohm and got["topic"]["name"] and "قانون اوم" in prompts[0]
    says(monkeypatch, {"found": "new", "name": "قانون كيرشوف الثاني", "about": "دايرة فيها بطاريتين"})
    got = ok(school.post(url, json={"text": "كرشوف التاني ببطاريتين"}))
    tid = got["topic"]["id"]
    assert got["topic"]["name"] == "قانون كيرشوف الثاني" and tid.startswith("x.physics.") and curriculum.about("t1", tid) == "دايرة فيها بطاريتين"
    assert any(x["id"] == tid for u in ok(school.get(f"{P}/curriculum/physics"))["units"] for x in u["topics"])
    says(monkeypatch, {"found": "list", "id": "made.up"})
    assert ok(school.post(url, json={"text": "asdf"}))["topic"] is None                      # an id that is not on the list is never taken
    says(monkeypatch, {"found": "other"})
    assert ok(school.post(url, json={"text": "الحملة الفرنسية"})) == {"found": "other", "topic": None, "about": ""}
    assert ok(school.post(url, json={"text": "الحملة الفرنسية", "as_it_is": True}))["topic"]["name"] == "الحملة الفرنسية"
    says(monkeypatch, AIServiceError("down"))
    assert ok(school.post(url, json={"text": "التأثير الكهروضوئي"}))["topic"]["name"] == "التأثير الكهروضوئي"
    as_user(school, "u1")
    assert school.post(url, json={"text": "x y"}).status_code == 403


def test_a_session_on_an_own_topic_teaches_exactly_that(school, writer):  # noqa: F811
    ok(join(school), 201)
    as_user(school, "t1")
    tid = curriculum.add_custom("t1", "physics", "قانون كيرشوف الثاني", "دايرة فيها بطاريتين")["id"]
    t = ok(school.post(f"{P}/teacher/classes/{school.cls}/sessions", json={"topic_id": tid, "type": "explain"}), 201)["id"]
    as_user(school, "u1")
    x = ok(school.post(f"{P}/ai-sessions/{t}/start?live=true"))
    assert "دايرة فيها بطاريتين" in writer[0] and "دايرة فيها بطاريتين" in writer[-1] and len(x["parts"]) == 8
    assert curriculum.about("u1", tid) == "دايرة فيها بطاريتين"
    assert store.list("lessons")[0]["id"].startswith("task-")


# ----------------------------------------------------------------------------- the teacher's book
def test_a_book_page_becomes_notes(school, monkeypatch):  # noqa: F811
    url = f"{P}/teacher/classes/{school.cls}/book-page"
    send = lambda: school.post(url, files={"photo": ("p.jpg", jpg(), "image/jpeg")})  # noqa: E731
    as_user(school, "t1")
    prompts = []
    monkeypatch.setattr(vision, "_ask", lambda img, after, prompt="": prompts.append(prompt) or ("TOPIC: Ohm's law\nIDEAS: V = I R, the current grows with the voltage", True))
    assert "V = I R" in ok(send())["notes"] and "Do not copy the book" in prompts[0]
    monkeypatch.setattr(vision, "_ask", lambda *a: ("UNREADABLE", True))
    assert send().status_code == 422
    monkeypatch.setattr(egyptian_books, "PAGES_PER_DAY", 2)
    assert send().status_code == 409
    as_user(school, "u1")
    assert send().status_code == 403


def test_the_guide_knows_every_subject_and_never_names_a_source():
    assert "- Solved examples carry the lesson" in egyptian_books.guide("math") and "Solved examples carry" not in egyptian_books.guide("arabic")
    assert "never copy a book" in egyptian_books.guide("anything")
