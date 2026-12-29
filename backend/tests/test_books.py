"""The school books: their lessons are the topics, and what they teach is in everything the AI writes."""
import json
from datetime import timedelta

import pytest

from app.core.config import get_settings
from app.core.exceptions import AIServiceError
from app.services import books, curriculum, groq_service, lesson, lesson_library, topic_finder, training, vision
from app.services.docstore import now_utc, store
from tests.test_api_v2 import api  # noqa: F401
from tests.test_learning_community import world  # noqa: F401
from tests.test_study_help import help_  # noqa: F401
from tests.test_teacher_platform import P, as_user, ok, school  # noqa: F401

NOTES = "COVERS: closed circuit\nTERMS: emf\nLAWS AND FACTS: I = V_B/(R + r)\n" + "HOW IT IS SOLVED: first the whole resistance, then the current. " * 5


def closed() -> str:
    return next(t["id"] for t in books.lessons("physics", "secondary:year_3") if t["en"] == "Ohm's law for a closed circuit")


@pytest.fixture()
def shelf(tmp_path, monkeypatch):
    """A server with books, and an AI that reads them. -> (folder, the prompts)."""
    monkeypatch.setattr(get_settings(), "BOOKS_DIR", str(tmp_path))
    monkeypatch.setattr(books, "_known", {})
    prompts = []
    monkeypatch.setattr(groq_service, "complete_patiently", lambda prompt, **k: prompts.append(prompt) or NOTES)
    (tmp_path / "text").mkdir()
    return tmp_path, prompts


def write(folder, tid, *pages):
    (folder / "text" / f"{tid}.txt").write_text("\f".join(pages), encoding="utf-8")


# ----------------------------------------------------------------------------- the contents
def test_every_year_has_its_books_in_their_order():
    all_ = books.catalogue()
    assert len(all_) > 1000 and {t["year"] for t in all_.values()} == set(books.YEARS.values())
    for t in all_.values():
        assert t["id"].split(".")[0] == t["subject"] and t["ar"] and t["en"] and t["unit_ar"] and t["editions"], t["id"]
        assert all(1 <= first <= last for _, first, last in t["editions"].values()), t["id"]
    assert len({t["unit_id"] for t in all_.values()}) > 150
    from app.services import subject_catalog
    assert all(subject_catalog.get(t["subject"]) for t in all_.values())       # every book belongs to a subject one can choose


def test_the_id_of_a_lesson_never_changes():
    assert closed() == "physics.s302a53.c4137855"  # evidence, lectures and lessons are saved under it


def test_a_year_with_a_book_has_exactly_its_lessons():
    s3, p2 = curriculum.all_for("physics", "secondary:year_3"), curriculum.all_for("science", "prep:year_2")
    assert s3[0]["year"] == "s3" and s3 == books.lessons("physics", "secondary year_3") and p2[0]["year"] == "p2"
    assert curriculum.all_for("physics") == curriculum.all_for("physics", "igcse:year_9") and "year" not in curriculum.all_for("physics")[0]
    assert len(curriculum.all_for("physics", "all")) >= len(s3) + len(curriculum.all_for("physics"))
    tree = curriculum.tree_for("u1", "physics", "ar", "secondary:year_3")
    assert sum(len(u["topics"]) for u in tree) == len(s3) and tree[0]["year"] == "s3"
    assert curriculum.label(closed(), "ar") == "قانون أوم للدائرة المغلقة" and curriculum.is_valid("u1", closed())
    assert curriculum.is_valid("u1", "physics.electricity.ohms_law")            # what was chosen before the books stays valid


def test_teacher_and_student_choose_from_the_book(school):  # noqa: F811
    as_user(school, "t1")
    tree = ok(school.get(f"{P}/curriculum/science?grade=prep:year_1"))["units"]
    assert tree[0]["topics"][0]["id"] == books.lessons("science", "prep:year_1")[0]["id"]
    school.fake.users["u1"].update(academic_level="secondary", academic_year="year_3")
    as_user(school, "u1")
    mine = ok(school.get(f"{P}/curriculum/physics"))["units"]
    assert [t["id"] for u in mine for t in u["topics"]] == [t["id"] for t in books.lessons("physics", "secondary:year_3")]


# ----------------------------------------------------------------------------- reading
def test_a_lesson_is_read_once_without_its_exercises(shelf):
    folder, prompts = shelf
    tid = closed()
    write(folder, tid, "The emf of a cell is the work done to move a unit charge. " * 6, "A closed circuit has an internal resistance. " * 6,
          "Choose the correct answer\n" + "\n".join(f"a. one\nb. two\nc. three\nd. SECRET{i}" for i in range(5)))
    assert books.read(tid) == NOTES.strip() and books.read(tid) == NOTES.strip()
    assert len(prompts) == 1 and "internal resistance" in prompts[0] and "SECRET1" not in prompts[0]
    assert books.is_read(tid) and "I = V_B/(R + r)" in books.context(tid) and books.RULES in books.context(tid)
    assert "Kirchhoff's laws" in books.context(tid).split("Lessons after it")[1]
    assert books.context("physics.electricity.ohms_law") == "" and books.context(None) == ""


def test_pictures_are_read_page_by_page_and_never_twice(shelf, monkeypatch):
    folder, _ = shelf
    tid = books.lessons("arabic", "secondary:year_3")[0]["id"]
    (folder / "pages" / tid).mkdir(parents=True)
    for n in range(1, 6):
        (folder / "pages" / tid / f"{n:02}.jpg").write_bytes(bytes([n]))
    seen, down = [], [True]

    def look(img, after, prompt=""):
        seen.append(img[0])
        if img[0] == 2 and down:
            down.pop()
            raise AIServiceError("down")
        return ("EXERCISES" if img[0] >= 3 else f"page {img[0]}: " + "the idea of the text. " * 12), True
    monkeypatch.setattr(vision, "_ask", look)
    books.read(tid)
    assert not books.is_read(tid) and books.notes(tid)          # half of it is better than nothing
    books.read(tid)
    assert books.is_read(tid) and seen == [1, 2, 2, 3, 4]       # after two pages of exercises the lesson is over


def test_nothing_breaks_without_the_books_folder(monkeypatch):
    monkeypatch.setattr(get_settings(), "BOOKS_DIR", "Z:/nowhere")
    monkeypatch.setattr(books, "_known", {})
    assert not books.can_read(closed()) and books.read(closed()) == "" and books.read_some() == 0
    assert "Lesson: قانون أوم" in books.context(closed()) and "(notes)" not in books.context(closed())


# ----------------------------------------------------------------------------- in what the AI writes
def test_the_shared_lesson_is_written_from_the_book_and_again_once_it_was_read(shelf, monkeypatch):
    folder, _ = shelf
    tid, got = closed(), []
    monkeypatch.setattr(lesson_library, "teaches", lambda slug: False)
    monkeypatch.setattr(lesson, "write_short", lambda **k: got.append(k) or ([{"title": "a", "text": "b"}], True))
    path = lesson_library.shared_path(tid, "ar", "secondary year_3")
    spec = {"subject": "Physics", "slug": "physics", "level": "secondary year_3", "topic": "Ohm", "lang": "ar", "topic_id": tid}
    lesson_library.ensure(path, spec)
    assert "Lessons before it" in got[0]["book"] and "V_B" not in got[0]["book"] and store.get(path)["book"] is False
    lesson_library.ensure(path, spec)
    assert len(got) == 1                                        # nothing new is known: not written again
    write(folder, tid, "The emf of a cell. " * 30)
    books.read(tid)
    lesson_library.ensure(path, spec)
    lesson_library.ensure(path, spec)
    assert len(got) == 2 and "V_B" in got[1]["book"] and store.get(path)["book"] is True


def test_questions_and_their_check_follow_the_book(world, shelf, monkeypatch):  # noqa: F811
    folder, _ = shelf
    tid, prompts = closed(), []
    write(folder, tid, "The emf of a cell. " * 30)
    books.read(tid)
    qs = [{"level": 1, "q": f"q{i}", "answer": "model", "hint": "h"} for i in range(6)]
    monkeypatch.setattr(groq_service, "complete", lambda prompt, **k: (prompts.append(prompt) or json.dumps({"lesson": "", "questions": qs}), "m"))
    checked = []
    monkeypatch.setattr(training.checker, "check", lambda q, **k: checked.append(k["book"]) or (q, k.get("lesson", "")))
    topic = {"topic_id": tid, "name": "Ohm", "subject_slug": "physics", "subject_name": "Physics", "is_lecture": False}
    training._write("u1", topic, "training", [], with_lesson=False)
    assert "I = V_B/(R + r)" in prompts[0] and "main reference" in prompts[0] and "V_B" in checked[0]


def test_the_assistant_knows_the_lesson_that_was_asked_about(world, shelf, monkeypatch):  # noqa: F811
    from app.api.routes import ai
    folder, _ = shelf
    world.fake.users["u1"].update(academic_level="secondary", academic_year="year_3")
    write(folder, closed(), "The emf of a cell. " * 30)
    books.read(closed())
    assert "V_B" in ai._book("u1", "physics", "اشرحلي قانون أوم للدائرة المغلقة", [])
    assert "V_B" in ai._book("u1", "physics", "مش فاهم", [{"role": "user", "content": "قانون أوم للدائرة المغلقة"}])
    other = ai._book("u1", "physics", "مش فاهم", [])
    assert "THE LESSONS OF THEIR SCHOOL BOOK" in other and "Kirchhoff" in other
    assert ai._book("u1", "philately", "hi", []) == ""


def test_a_work_on_several_lessons_shares_the_room(shelf):
    ids = [t["id"] for t in books.lessons("physics", "secondary:year_3")[:4]]
    for t in ids:
        store.set(f"book_notes/{t}", {"text": "n" * 4000, "version": books.VERSION, "complete": True, "at": now_utc() - timedelta(days=1)})
    text = books.for_topics([*ids, "physics.electricity.ohms_law", None, ids[0]], 4000)
    assert text.count("n" * 1000) == 4 and "n" * 1001 not in text and text.count(books.RULES) == 1 and books.for_topics([]) == ""


def test_the_finder_shows_the_ai_the_lessons_of_that_year(monkeypatch):
    prompts = []
    monkeypatch.setattr(groq_service, "complete", lambda prompt, **k: (prompts.append(prompt) or json.dumps({"found": "list", "id": closed()}), "m"))
    got = topic_finder.find("t1", {"id": "c", "subject_slug": "physics", "grade": "secondary:year_3"}, "closed circuit")
    assert got["topic"]["id"] == closed() and "Kirchhoff's laws" in prompts[0] and "ohms_law" not in prompts[0]


def test_an_answer_that_does_not_fit_the_minute_gets_a_smaller_one():
    class TooBig(Exception):
        status_code = 413
    e = TooBig("Request too large for model on tokens per minute (TPM): Limit 8000, Requested 9100, please reduce")
    assert groq_service._smaller(e, 6000) == 4850 and groq_service._smaller(e, 1500) is None and groq_service._smaller(ValueError("x"), 6000) is None
