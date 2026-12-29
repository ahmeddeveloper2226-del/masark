"""
Per-lecture study tools, one pair of buttons on every lecture card:

  - Notes & rules          GET/PUT  /subjects/{enrollment}/lectures/{lecture}/notes
  - "Test your             GET      .../explain          (saved chat + summary + quiz state)
     understanding" AI     POST     .../explain          (one chat turn; during the quiz: an answer)
                           POST     .../explain/quiz     (finished explaining: questions from the explanation)
                           POST     .../explain/summary  (lecture summary)
                           DELETE   .../explain          (start over)

Everything is saved per lecture, so the student can reopen it any time.
"""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request

from app.core.exceptions import MasarkError, NotFoundError
from app.core.rate_limit import limiter
from app.core.security import CurrentUser, get_current_user
from app.models.ai import (
    LectureExplainRequest, LectureExplainResponse, LectureExplainState,
    LectureExplainSummaryResponse, LectureNotesResponse, LectureNotesUpdate, QuizResult, QuizState,
)
from app.services import books, firestore_service as db
from app.services import academic, explain_style, plan_sync, points, weak_spots
from app.services.schedule_service import display_title
from app.services.groq_service import (
    lecture_explain_chat, lecture_explain_summary, lecture_quiz_grade, lecture_quiz_questions,
)

router = APIRouter(prefix="/subjects/{enrollment_id}/lectures/{lecture_id}", tags=["lecture-study"])

# A runaway chat would otherwise grow forever and cost tokens on every turn.
_MAX_USER_MESSAGES = 80

# Passing the test (at least half the points) means the lecture is understood: it is marked done.
PASS_RATIO = 0.5


def _load_context(uid: str, enrollment_id: str, lecture_id: str) -> tuple[dict, dict, str]:
    """Returns (enrollment, lecture, language). 404s if either isn't the user's."""
    enrollment = db.get_enrollment(uid, enrollment_id)
    if not enrollment:
        raise NotFoundError("Subject not found")
    lecture = db.get_lecture(uid, enrollment_id, lecture_id)
    if not lecture:
        raise NotFoundError("Lecture not found")
    profile = db.get_user(uid) or {}
    return enrollment, lecture, profile.get("language", "ar")


@router.get("/notes", response_model=LectureNotesResponse)
@limiter.limit("60/minute")
def get_notes(
    enrollment_id: str, lecture_id: str, request: Request,
    user: CurrentUser = Depends(get_current_user),
):
    _load_context(user.uid, enrollment_id, lecture_id)
    return db.get_lecture_notes(user.uid, enrollment_id, lecture_id)


@router.put("/notes", response_model=LectureNotesResponse)
@limiter.limit("60/minute")
def save_notes(
    enrollment_id: str, lecture_id: str, payload: LectureNotesUpdate, request: Request,
    user: CurrentUser = Depends(get_current_user),
):
    _load_context(user.uid, enrollment_id, lecture_id)
    return db.save_lecture_notes(user.uid, enrollment_id, lecture_id, payload.notes, payload.rules)


@router.get("/explain", response_model=LectureExplainState)
@limiter.limit("60/minute")
def get_explain(
    enrollment_id: str, lecture_id: str, request: Request,
    user: CurrentUser = Depends(get_current_user),
):
    _load_context(user.uid, enrollment_id, lecture_id)
    return db.get_lecture_explain(user.uid, enrollment_id, lecture_id)


def _fmt_score(x: float) -> str:
    return str(int(x)) if float(x).is_integer() else f"{x:.1f}"


def _question_text(q: QuizState, lang: str) -> str:
    n, i = q.total, q.index + 1
    return (f"**Question {i}/{n}:** " if lang == "en" else f"**سؤال {i}/{n}:** ") + q.questions[q.index]


def _passed(q: QuizState) -> bool:
    return q.total > 0 and q.score / q.total >= PASS_RATIO


def _final_text(q: QuizState, lang: str, completed: bool = False) -> str:
    pct = q.score / max(1, q.total)
    score = f"{_fmt_score(q.score)}/{q.total}"
    if lang == "en":
        head = f"🎯 **Quiz finished: {score}**"
        body = ("You really understood this lecture. Great work!" if pct >= 0.8 else
                "You understood most of it. Review the points above and try again." if pct >= PASS_RATIO else
                "Go over the lecture again, then explain it and test yourself once more.")
        done = "\n✅ The lecture is now marked done (watched + homework)." if completed else ""
        return f"{head}\n{body}{done}\nYou can get the lecture summary now."
    head = f"🎯 **خلصت الاختبار: {score}**"
    body = ("فاهم المحاضرة كويس جداً، برافو عليك!" if pct >= 0.8 else
            "فاهم أغلبها. راجع النقط اللي فوق وجرّب تاني." if pct >= PASS_RATIO else
            "محتاج تراجع المحاضرة تاني، وبعدين اشرحها واختبر نفسك من الأول.")
    done = "\n✅ المحاضرة اتعلّمت إنها خلصت (مشاهدة + واجب)." if completed else ""
    return f"{head}\n{body}{done}\nتقدر تطلب ملخص المحاضرة دلوقتي."


_VERDICT_ICON = {"correct": "✅", "partial": "🟡", "wrong": "❌"}


@router.post("/explain/quiz", response_model=LectureExplainResponse)
@limiter.limit("6/minute")
def explain_quiz_start(
    enrollment_id: str, lecture_id: str, request: Request,
    user: CurrentUser = Depends(get_current_user),
):
    """'I finished explaining': build questions from the student's own explanation and ask the first."""
    enrollment, lecture, lang = _load_context(user.uid, enrollment_id, lecture_id)
    state = db.get_lecture_explain(user.uid, enrollment_id, lecture_id)
    history = state["messages"]
    old = state.get("quiz")
    if old:  # a new round: questions come from the explanation part only, not from old quiz answers
        history = history[: int(old.get("explain_messages") or len(history))]
    if not any(m["role"] == "user" for m in history):
        raise MasarkError("Explain the lecture to the AI first, then start the test.", status_code=422)

    questions = lecture_quiz_questions(
        subject_name=enrollment.get("subject_name") or enrollment.get("subject_slug", ""),
        lecture_title=display_title(lecture, lang), history=history, lang_hint=explain_style.choice(db.get_user(user.uid)),
    )
    quiz = QuizState(questions=questions, explain_messages=len(history),
                     started_at=f"{datetime.now(timezone.utc):%Y%m%d%H%M%S}")
    intro = (f"Great! Now I'll ask you {quiz.total} questions from your own explanation to make sure you got it. "
             "Answer in your own words 👇" if lang == "en" else
             f"تمام! دلوقتي هسألك {quiz.total} أسئلة من شرحك عشان نتأكد إنك فهمت. جاوب بأسلوبك 👇")
    reply = f"{intro}\n\n{_question_text(quiz, lang)}"
    db.append_lecture_explain_message(user.uid, enrollment_id, lecture_id, "model", reply)
    db.save_lecture_explain_quiz(user.uid, enrollment_id, lecture_id, quiz.model_dump())
    return LectureExplainResponse(reply=reply, quiz=quiz)


def _record_answer(uid: str, enrollment: dict, lecture: dict, quiz: QuizState, item: dict) -> None:
    """Every graded answer goes into the academic record, under this round of this lecture's test."""
    academic.add_item(uid, academic.test_id(lecture["id"], quiz.started_at),
                      academic.lecture_meta(enrollment, lecture, kind="understanding_test", source="masark_test"), item)


def _quiz_answer(enrollment: dict, lecture: dict, lang: str, uid: str, enrollment_id: str, lecture_id: str,
                 history: list[dict], quiz: QuizState, answer: str) -> LectureExplainResponse:
    question = quiz.questions[quiz.index]
    verdict, feedback = lecture_quiz_grade(
        subject_name=enrollment.get("subject_name") or enrollment.get("subject_slug", ""),
        lecture_title=display_title(lecture, lang), history=history[: quiz.explain_messages or len(history)],
        question=question, answer=answer, lang_hint=explain_style.choice(db.get_user(uid)),
    )
    quiz.results.append(QuizResult(question=question, answer=answer, verdict=verdict, feedback=feedback))
    # a missed point becomes a weak spot to practise later
    weak_spots.record(uid, enrollment={**enrollment, "id": enrollment_id}, lecture={**lecture, "id": lecture_id},
                      question=question, answer=answer, verdict=verdict, feedback=feedback)
    academic.safely(_record_answer, uid, {**enrollment, "id": enrollment_id}, {**lecture, "id": lecture_id},
                    quiz, {"question": question, "answer": answer, "verdict": verdict, "feedback": feedback})
    quiz.score += 1 if verdict == "correct" else 0.5 if verdict == "partial" else 0
    quiz.index += 1
    reply = f"{_VERDICT_ICON[verdict]} {feedback}".strip()
    completed = False
    if quiz.index < quiz.total:
        reply += "\n\n" + _question_text(quiz, lang)
    else:
        quiz.phase = "done"
        if _passed(quiz):  # one source of truth: the lecture, its subject counts and the plan all update
            profile = db.get_user(uid) or {}
            completed = plan_sync.complete_lecture(uid, profile.get("timezone"), enrollment_id, lecture)
        reply += "\n\n" + _final_text(quiz, lang, completed)
        # points for the first finished test of this lecture (correct = full, partial = half)
        points.award(uid, f"quiz:{lecture_id}", quiz.score * points.POINTS["quiz_correct"], "quiz", subject=enrollment.get("subject_slug"))
    db.append_lecture_explain_message(uid, enrollment_id, lecture_id, "user", answer)
    db.append_lecture_explain_message(uid, enrollment_id, lecture_id, "model", reply)
    db.save_lecture_explain_quiz(uid, enrollment_id, lecture_id, quiz.model_dump())
    return LectureExplainResponse(reply=reply, quiz=quiz, lecture_completed=completed)


@router.post("/explain", response_model=LectureExplainResponse)
@limiter.limit("15/minute")
def explain_turn(
    enrollment_id: str, lecture_id: str, payload: LectureExplainRequest, request: Request,
    user: CurrentUser = Depends(get_current_user),
):
    enrollment, lecture, lang = _load_context(user.uid, enrollment_id, lecture_id)
    state = db.get_lecture_explain(user.uid, enrollment_id, lecture_id)
    history = state["messages"]
    if sum(1 for m in history if m["role"] == "user") >= _MAX_USER_MESSAGES:
        raise MasarkError("This chat is full. Start a new one to keep going.", status_code=429)

    # during the test, a message is the answer to the current question
    quiz = QuizState(**state["quiz"]) if state.get("quiz") else None
    if quiz and quiz.phase == "quiz" and quiz.index < quiz.total:
        return _quiz_answer(enrollment, lecture, lang, user.uid, enrollment_id, lecture_id, history, quiz,
                            payload.message)

    reply = lecture_explain_chat(
        subject_name=enrollment.get("subject_name") or enrollment.get("subject_slug", ""),
        lecture_title=display_title(lecture, lang),
        history=history,
        message=payload.message,
        book=books.for_topics(lecture.get("topic_ids"), 3000),
        lang_hint=explain_style.choice(db.get_user(user.uid)),
    )
    # Save only after the AI answered, so a failed call never leaves a lone
    # user message in the history.
    db.append_lecture_explain_message(user.uid, enrollment_id, lecture_id, "user", payload.message)
    db.append_lecture_explain_message(user.uid, enrollment_id, lecture_id, "model", reply)
    return LectureExplainResponse(reply=reply)


@router.post("/explain/summary", response_model=LectureExplainSummaryResponse)
@limiter.limit("6/minute")
def explain_summary(
    enrollment_id: str, lecture_id: str, request: Request,
    user: CurrentUser = Depends(get_current_user),
):
    enrollment, lecture, lang = _load_context(user.uid, enrollment_id, lecture_id)
    history = db.get_lecture_explain(user.uid, enrollment_id, lecture_id)["messages"]
    if not any(m["role"] == "user" for m in history):
        raise MasarkError("Explain the lecture to the AI first, then ask for the summary.", status_code=422)

    summary = lecture_explain_summary(
        subject_name=enrollment.get("subject_name") or enrollment.get("subject_slug", ""),
        lecture_title=display_title(lecture, lang),
        history=history,
        lang_hint=explain_style.choice(db.get_user(user.uid)),
    )
    db.save_lecture_explain_summary(user.uid, enrollment_id, lecture_id, summary)
    return LectureExplainSummaryResponse(summary=summary)


@router.delete("/explain")
@limiter.limit("20/minute")
def reset_explain(
    enrollment_id: str, lecture_id: str, request: Request,
    user: CurrentUser = Depends(get_current_user),
):
    _load_context(user.uid, enrollment_id, lecture_id)
    db.reset_lecture_explain(user.uid, enrollment_id, lecture_id)
    return {"detail": "reset"}