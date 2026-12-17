"""Tests for the per-lecture notes + explain-to-AI features (no network/Firestore)."""
import pytest
from app.models.ai import LectureNotesUpdate
from app.services import groq_service as g


def test_notes_limits():
    LectureNotesUpdate(notes="x" * 20000, rules="")
    try:
        LectureNotesUpdate(notes="x" * 20001, rules="")
    except Exception:
        return
    raise AssertionError("oversized notes should be rejected")


def test_explain_prompt_has_all_behaviours():
    p = g._explain_system_prompt("Physics", "Lecture 3", "ar")
    assert "Physics" in p and "Lecture 3" in p
    for needle in ("LEARNER MODE", "CORRECTIONS", "TEACHER MODE", "CHECK-BACK", "explain it back"):
        assert needle in p
    assert "Egyptian" in p


def test_explain_chat_passes_history_and_trims(monkeypatch):
    seen = {}

    def fake_generate(model, prompt, **kw):
        seen["prompt"], seen["kw"] = prompt, kw
        return "  ok  "

    monkeypatch.setattr(g, "_generate", fake_generate)
    history = [{"role": "user" if i % 2 == 0 else "model", "content": str(i)} for i in range(100)]
    out = g.lecture_explain_chat(subject_name="S", lecture_title="T", history=history, message="hi")
    assert out == "ok"
    assert len(seen["kw"]["history"]) == g._EXPLAIN_MAX_TURNS
    assert seen["kw"]["history"][-1]["content"] == "99"


def test_summary_transcript_labels_roles(monkeypatch):
    seen = {}
    monkeypatch.setattr(g, "_generate", lambda model, prompt, **kw: seen.setdefault("p", prompt) and "sum")
    g.lecture_explain_summary(
        subject_name="S", lecture_title="T",
        history=[{"role": "user", "content": "A is B"}, {"role": "model", "content": "Not quite"}],
    )
    assert "STUDENT: A is B" in seen["p"] and "CLASSMATE: Not quite" in seen["p"]

# ------------------------------------------------------------------ "test your understanding" quiz
import json as _json  # noqa: E402

from app.api.routes import lecture_study as ls  # noqa: E402
from app.models.ai import QuizState  # noqa: E402

CONVO = [{"role": "user", "content": "Ohm's law: V = I R"}, {"role": "model", "content": "Nice, why does I drop?"}]


def test_quiz_questions_come_from_the_conversation_and_are_validated(monkeypatch):
    seen = {}

    def fake_complete(prompt, **kw):
        seen["p"] = prompt
        return _json.dumps({"questions": ["What is V?", " ", "Why does I drop?", "q3", "q4", "q5", "q6"]}), "m"

    monkeypatch.setattr(g, "complete", fake_complete)
    qs = g.lecture_quiz_questions(subject_name="Physics", lecture_title="L1", history=CONVO)
    assert qs == ["What is V?", "Why does I drop?", "q3", "q4", "q5"]          # blanks dropped, max 5
    assert "STUDENT: Ohm's law: V = I R" in seen["p"] and "Never ask about anything that did not come up" in seen["p"]


def test_quiz_with_too_few_questions_is_an_error(monkeypatch):
    monkeypatch.setattr(g, "complete", lambda p, **k: (_json.dumps({"questions": ["only one"]}), "m"))
    try:
        g.lecture_quiz_questions(subject_name="P", lecture_title="L", history=CONVO)
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_grade_normalises_unknown_verdicts(monkeypatch):
    monkeypatch.setattr(g, "complete", lambda p, **k: (_json.dumps({"verdict": "Maybe", "feedback": "close"}), "m"))
    assert g.lecture_quiz_grade(subject_name="P", lecture_title="L", history=CONVO, question="q", answer="a") \
        == ("partial", "close")


def test_quiz_flow_scores_in_code(monkeypatch):
    saved, msgs = {}, []
    monkeypatch.setattr(ls.db, "append_lecture_explain_message", lambda *a: msgs.append(a[3:]))
    monkeypatch.setattr(ls.db, "save_lecture_explain_quiz", lambda *a: saved.update(a[3]))
    verdicts = iter([("correct", "Yes!"), ("partial", "Almost: I drops because R grows.")])
    monkeypatch.setattr(ls, "lecture_quiz_grade", lambda **kw: next(verdicts))
    monkeypatch.setattr(ls.db, "get_user", lambda uid: {"timezone": "Africa/Cairo"})
    completed = []
    monkeypatch.setattr(ls.plan_sync, "complete_lecture", lambda *a, **k: completed.append(a) or True)

    quiz = QuizState(questions=["What is V?", "Why does I drop?"], explain_messages=2)
    r1 = ls._quiz_answer({"subject_name": "P"}, {"title": "L"}, "en", "u", "e", "l", CONVO, quiz, "V = I R")
    assert r1.quiz.index == 1 and r1.quiz.phase == "quiz" and "**Question 2/2:** Why does I drop?" in r1.reply
    r2 = ls._quiz_answer({"subject_name": "P"}, {"title": "L"}, "en", "u", "e", "l", CONVO, r1.quiz, "R?")
    assert r2.quiz.phase == "done" and r2.quiz.score == 1.5
    assert "Quiz finished: 1.5/2" in r2.reply and saved["phase"] == "done"
    assert msgs[0] == ("user", "V = I R")
    # passed (1.5/2 >= 50%): the lecture itself is marked done, and the reply says so
    assert r2.lecture_completed and len(completed) == 1 and "marked done" in r2.reply
    assert not r1.lecture_completed


def test_failed_quiz_does_not_complete_the_lecture(monkeypatch):
    monkeypatch.setattr(ls.db, "append_lecture_explain_message", lambda *a: None)
    monkeypatch.setattr(ls.db, "save_lecture_explain_quiz", lambda *a: None)
    monkeypatch.setattr(ls, "lecture_quiz_grade", lambda **kw: ("wrong", "No."))
    monkeypatch.setattr(ls.plan_sync, "complete_lecture", lambda *a, **k: pytest.fail("must not complete"))
    quiz = QuizState(questions=["q1", "q2"], explain_messages=2, index=1, score=0.5)
    r = ls._quiz_answer({"subject_name": "P"}, {"title": "L"}, "en", "u", "e", "l", CONVO, quiz, "dunno")
    assert r.quiz.phase == "done" and not r.lecture_completed and "marked done" not in r.reply


def test_complete_lecture_sets_both_flags_and_ticks_the_plan(monkeypatch):
    from app.services import plan_sync
    updates, ticks, recounts = [], [], []
    monkeypatch.setattr(plan_sync.db, "update_lecture", lambda uid, e, l, upd: updates.append(upd))
    monkeypatch.setattr(plan_sync.db, "get_enrollment", lambda uid, e: {"subject_slug": "physics"})
    monkeypatch.setattr(plan_sync.lecture_service, "recount_subject", lambda uid, e: recounts.append(e))
    monkeypatch.setattr(plan_sync, "mark_plan_tasks", lambda *a: ticks.append(a[4]))
    online = {"id": "l1", "type": "online", "watch_done": False, "homework_done": False}
    assert plan_sync.complete_lecture("u", None, "e", online)
    assert updates[0]["watch_done"] and updates[0]["homework_done"] and updates[0]["completed_at"]
    assert sorted(ticks) == ["homework", "watch"] and recounts == ["e"]

    updates.clear(); ticks.clear()
    offline = {"id": "l2", "type": "offline", "watch_done": None, "homework_done": False}
    assert plan_sync.complete_lecture("u", None, "e", offline)
    assert "watch_done" not in updates[0] and ticks == ["homework"]

    done = {"id": "l3", "type": "online", "watch_done": True, "homework_done": True}
    assert not plan_sync.complete_lecture("u", None, "e", done)


def test_final_text_arabic():
    q = QuizState(questions=["a", "b", "c", "d"], index=4, score=4, phase="done")
    assert "4/4" in ls._final_text(q, "ar") and "برافو" in ls._final_text(q, "ar")
