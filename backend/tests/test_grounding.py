"""The anti-hallucination layer: AI text about the student's own data is verified, and the coach
is given the student's real data instead of guessing."""
import json
from datetime import date

from app.services import coach_context as C
from app.services import grounding as G
from app.services.planner import narrative as N

FROM, END = date(2026, 12, 2), date(2026, 12, 4)


# ------------------------------------------------------------------ numbers
def test_extract_numbers_reads_arabic_digits_and_decimals():
    assert G.extract_numbers("فاضل ٣ مهام و 45 دقيقة، 1.5 ساعة") == {3.0, 45.0, 1.5}


def test_allowed_numbers_include_hour_forms_of_minutes():
    allowed = G.allowed_numbers(["90 minutes in total"])
    assert {90.0, 1.5, 1.0, 30.0} <= allowed
    assert G.invented_numbers("ساعة ونص = 90 دقيقة", allowed) == set()
    assert G.invented_numbers("حوالي 120 دقيقة", allowed) == {120.0}


# ------------------------------------------------------------------ subjects
def test_mentioned_subjects_understand_dialect_and_prefixes():
    assert G.mentioned_subject_slugs("ابدأ بالفيزياء وبعدين الكيميا") == {"physics", "chemistry"}
    assert G.mentioned_subject_slugs("Start with Physics, then maths") == {"physics", "math"}
    assert G.mentioned_subject_slugs("ذاكر كويس النهاردة") == set()


def test_invented_subjects_flags_subjects_the_student_does_not_have():
    have = G.slugs_for_names(["فيزياء", "Math"])
    assert G.invented_subjects("ركّز على الفيزياء والرياضيات", have) == set()
    assert G.invented_subjects("ركّز على الكيمياء", have) == {"chemistry"}


# ------------------------------------------------------------------ narrative verification
TASKS = [
    {"day": "2026-12-02", "subject_name": "Physics", "lecture_title": "L1", "kind": "watch", "estimated_minutes": 45, "is_done": False},
    {"day": "2026-12-03", "subject_name": "Math", "lecture_title": "L2", "kind": "homework", "estimated_minutes": 30, "is_done": False},
]


def narr(out):
    return N.build_narrative(lambda *a, **k: (json.dumps(out), "strong"), student_name="Ali", level="secondary",
                             plan_from=FROM, week_end=END, tasks=TASKS, facts=["2 tasks left this week, 1h 15m in total"])


def test_summary_with_an_invented_number_is_replaced_by_the_template():
    sar, sen, notes, model = narr({"summary_ar": "عندك 7 مهام", "summary_en": "You have 7 tasks", "day_notes": {}})
    assert "7" not in sen and "2" in sen          # template, which uses the real count
    assert model is None


def test_summary_naming_a_subject_not_in_the_plan_is_rejected():
    sar, sen, notes, model = narr({"summary_ar": "ركز على الكيمياء", "summary_en": "Focus on chemistry", "day_notes": {}})
    assert "chemistry" not in sen.lower()


def test_day_note_with_another_days_subject_falls_back_but_good_one_is_kept():
    out = {"summary_ar": "أسبوع خفيف", "summary_en": "A light week", "day_notes": {
        "2026-12-02": {"ar": "ابدأ بالرياضيات", "en": "Start with math"},            # math is not on that day
        "2026-12-03": {"ar": "واجب الرياضيات 30 دقيقة بس", "en": "Math homework, only 30m"},
    }}
    sar, sen, notes, model = narr(out)
    assert model == "strong" and sen == "A light week"
    assert "math" not in notes["2026-12-02"].en.lower()                              # replaced by the template
    assert notes["2026-12-03"].en == "Math homework, only 30m"


def test_template_day_notes_name_the_first_task_not_today():
    _, _, notes = N.template_text(TASKS, 0)
    assert "النهاردة" not in notes["2026-12-03"].ar and "Math" in notes["2026-12-03"].en


# ------------------------------------------------------------------ coach context
def test_coach_context_lists_only_real_data():
    subjects = [{"id": "e1", "subject_name": "فيزياء", "subject_slug": "physics", "upload_days": [], "offline_days": []}]
    lectures = {"e1": [{"id": "l1", "number": 1, "title": "الكهربية", "type": "online", "lecture_date": "2026-11-28",
                         "watch_done": False, "homework_done": False}]}
    ctx = C.build_context(profile={"full_name": "Ali Hassan", "language": "ar"}, today=FROM,
                          subjects=subjects, lectures_by_subject=lectures, plan=None)
    assert "فيزياء" in ctx and "الكهربية" in ctx and "Ali" in ctx
    assert "not built yet" in ctx
    assert G.mentioned_subject_slugs(ctx) == {"physics"}


def test_coach_context_without_subjects_says_so():
    ctx = C.build_context(profile={}, today=FROM, subjects=[], lectures_by_subject={}, plan=None)
    assert "none added yet" in ctx


def test_coach_context_reads_todays_plan():
    plan = {"tasks": [{"id": "w_0", "day": "2026-12-02", "subject_name": "Physics", "lecture_title": "L1", "kind": "watch",
                       "estimated_minutes": 45, "is_done": False}]}
    subjects = [{"id": "e1", "subject_name": "Physics", "subject_slug": "physics"}]
    ctx = C.build_context(profile={}, today=FROM, subjects=subjects, lectures_by_subject={"e1": []}, plan=plan)
    assert "TODAY'S PLAN (1 left" in ctx and "L1" in ctx


def test_plan_requests_get_the_plan_button():
    assert C.suggested_action("اعملي خطة للأسبوع") == "plan"
    assert C.suggested_action("Can you make me a schedule?") == "plan"
    assert C.suggested_action("أنا زهقان") is None
