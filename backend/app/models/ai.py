from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class ChatRole(str):
    USER = "user"
    MODEL = "model"


class ChatMessage(BaseModel):
    role: str  # "user" | "model"
    content: str
    created_at: datetime | None = None


class ProcrastinationSessionRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)


class ProcrastinationSessionResponse(BaseModel):
    reply: str
    session_id: str
    suggested_actions: list[str] = Field(default_factory=list)
    action: str | None = None  # "plan" -> the app shows a "Build / open my plan" button under the reply


class ChatHistoryResponse(BaseModel):
    messages: list[ChatMessage] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)


class SubjectQARequest(BaseModel):
    subject_slug: str
    question: str = Field(..., min_length=1, max_length=2000)


class SubjectQAResponse(BaseModel):
    answer: str
    subject_slug: str


# --- Per-lecture study tools -------------------------------------------------
class LectureNotesUpdate(BaseModel):
    notes: str = Field("", max_length=20000)
    rules: str = Field("", max_length=20000)


class LectureNotesResponse(BaseModel):
    notes: str = ""
    rules: str = ""
    updated_at: datetime | None = None


class LectureExplainRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)


class QuizResult(BaseModel):
    question: str
    answer: str
    verdict: str  # "correct" | "partial" | "wrong"
    feedback: str = ""


class QuizState(BaseModel):
    """'Test your understanding': after explaining, the student answers questions built from
    their own explanation. Counting and scoring are done in code, never by the AI."""
    phase: str = "quiz"  # "quiz" (answering) | "done"
    questions: list[str] = Field(default_factory=list)
    index: int = 0  # the question being answered now
    results: list[QuizResult] = Field(default_factory=list)
    score: float = 0  # correct = 1, partial = 0.5
    explain_messages: int = 0  # how many chat messages were the explanation (the quiz is built from those)
    started_at: str = ""  # names this round in the academic record ("" = started before the record existed)

    @property
    def total(self) -> int:
        return len(self.questions)


class LectureExplainResponse(BaseModel):
    reply: str
    quiz: QuizState | None = None
    # True when this answer finished a passed test and the lecture was marked done (watched + homework)
    lecture_completed: bool = False


class LectureExplainState(BaseModel):
    messages: list[ChatMessage] = Field(default_factory=list)
    summary: str = ""
    summary_at: datetime | None = None
    quiz: QuizState | None = None


class LectureExplainSummaryResponse(BaseModel):
    summary: str