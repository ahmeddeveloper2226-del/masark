"""For a teacher who knows the lesson: from somebody who knows to somebody who explains, wakes interest and makes sure it was understood.

  baseline   they teach the lesson into the microphone, without any help            -> the rubric, strengths, specific problems
  skills     hook, simplification, analogies, storytelling, questioning, scaffolding -> each one tried on THIS lesson; their weak ones first
  example    the same lesson explained very well, section by section                 -> they write what it does that they did not
  sections   they teach it again in small sections, each one judged on its own       -> repeat until it works
  final      the whole lesson again                                                  -> the same rubric, next to the first one
"""
from __future__ import annotations

import json

from app.core.exceptions import MasarkError
from app.services import animation

from . import TRY_PASS, ask, clean, kept, lines, mark, material, rows, rubric, rule, said

STAGES = ("baseline", "skills", "example", "sections", "final")
TRIES = 3
SKILLS = {   # skill -> (what it is for the AI, the criteria it repairs)
    "hook": ("The hook: the first 60-90 seconds that make students want this lesson: a surprising question, a small problem, an object, a prediction. It is about the lesson itself.", ("opening",)),
    "simplify": ("Simplification: a hard idea cut into its smallest parts, said in everyday words first and with its term after that, one idea in a sentence.", ("clarity",)),
    "analogy": ("Analogies: something students know well that behaves the same way; what stands for what is said; and where the comparison stops being true.", ("examples",)),
    "story": ("Storytelling: somebody with a problem, what they tried, how the idea of the lesson solved it. Short, and the idea is the turning point.", ("opening", "flow")),
    "question": ("Questioning: questions that show who understood ('what happens if…', 'why not…'), time to think, and what to do with a wrong answer. Never 'do you understand?'.", ("check", "interaction")),
    "scaffold": ("Scaffolding: I do it, we do it, you do it. Help at the start, then less and less help until the student works alone.", ("steps", "flow")),
}
DESCRIBED = "The teacher teaches at an Egyptian preparatory or secondary school and knows this lesson."


def begin() -> dict:
    return {"stage": "baseline", "d": {}}


def ready(t: dict, r: dict) -> bool:
    st, lang = r["stage"], r["lang"]
    if st == "skills":
        return kept(t, lang, "skills") is not None
    if st in ("example", "sections"):
        return kept(t, lang, "example") is not None
    return True


def prepare(t: dict, r: dict, about: str) -> None:
    lang = r["lang"]
    if r["stage"] == "skills":
        material(t, lang, "skills", lambda: _skills(about, lang),
                 lambda m: [(v, f, what) for v in m.values() for f, what in (("idea", "the skill"), ("strong", "words for the class"), ("task", "a task for the teacher"))], about)
    elif r["stage"] in ("example", "sections"):
        material(t, lang, "example", lambda: _example(about, lang), lambda m: [(x, "say", "words for the class") for x in m["sections"]], about)


def _skills(about: str, lang: str) -> dict:
    got = ask(f"""
You train a teacher in six teaching skills, all on ONE lesson. {DESCRIBED} {about}
THE SKILLS
{chr(10).join(f"{k}: {v[0]}" for k, v in SKILLS.items())}
For each skill write, for THIS lesson and not in general:
"idea": 2-3 sentences: what it does in the head of a student, and how to do it.
"steps": 3 short steps a teacher can follow.
"weak": the usual way teachers begin or say it here (one or two sentences in the teacher's own words).
"strong": the same moment done well with this skill: the exact words the teacher could say in class (3-6 sentences). Correct in every fact and number.
"task": spoken to the teacher ("explain … now with …"): which small piece of this lesson, another one than in "strong", they shall now say to their class with this skill. Only
the task, not its solution and not the words for it.
Only well-established facts. {rule(lang)}
Return JSON: {{"hook": {{"idea": "", "steps": ["", "", ""], "weak": "", "strong": "", "task": ""}}, ...all six}}""".strip(), room=5500, effort="medium", best=True)
    out = {}
    for k in SKILLS:
        x = got.get(k) if isinstance(got.get(k), dict) else {}
        out[k] = {**{f: clean(x.get(f), 1500) for f in ("idea", "weak", "strong", "task")}, "steps": lines(x.get("steps"), 5, 300)}
        if not out[k]["strong"] or not out[k]["task"]:
            raise MasarkError("The AI is busy right now. Try again in a minute.", status_code=503)
    return out


def _example(about: str, lang: str) -> dict:
    got = ask(f"""
Write a model lesson: how an outstanding teacher explains this, word for word, for other teachers to study. {about}
4 or 5 sections: the hook; the main idea from something students know; the rule or core step by step; a worked example with every step; checking understanding with a typical
mistake. Each section grows out of the one before.
What makes it outstanding: the hook is a real puzzle or a surprise whose answer needs this lesson, and it is answered later in the lesson; the main idea is understood from the
familiar thing BEFORE any formula or definition; every step of the example says why; the mistake is one of understanding, not of copying a sign, and it is repaired by showing why
it cannot be. The student's answers are sometimes wrong or half right, as in life, and the teacher builds on them. No praise without content, no "we will now learn".
"title": short. "goal": what the student can do after this section (one sentence). "say": what the teacher says, 90 to 160 words, in the voice of a real class: questions to the
students, their likely answer and the reaction to it. A line of working stands alone on its own line between backticks. "why": 1-2 sentences for the teacher: which skill is at
work here and what it does.
Only well-established facts; check every calculation silently, never write it down twice. {rule(lang)}
Return JSON: {{"sections": [{{"title": "", "goal": "", "say": "", "why": ""}}]}}""".strip(), room=5500, effort="medium", best=True)
    out = [{k: clean(x.get(k), n) for k, n in (("title", 150), ("goal", 400), ("say", 2600), ("why", 700))} for x in rows(got.get("sections"), 5)]
    out = [x for x in out if x["title"] and len(x["say"]) > 80]
    if len(out) < 3:
        raise MasarkError("The AI is busy right now. Try again in a minute.", status_code=503)
    return {"sections": out}


def _order(base: dict) -> list[str]:
    """The skills this teacher needs most come first."""
    weak = {k: min(base["marks"].get(c, rubric.LEVELS) for c in crit) for k, (_, crit) in SKILLS.items()}
    return sorted(SKILLS, key=lambda k: weak[k])


def act(t: dict, r: dict, do: str, x: dict, about: str) -> dict:
    """-> what changes in the run."""
    st, d, lang = r["stage"], r["d"], r["lang"]
    if do == "teach" and st in ("baseline", "final"):
        if d.get(st):
            raise MasarkError("This recording was already assessed.", status_code=409)
        text = said(x.get("text"), 300, 20000)
        got = {**rubric.judge(text, about=about, lang=lang, seconds=x["seconds"]), "text": text}
        d[st] = got
        if st == "baseline":
            d["order"] = _order(got)
            return {"d": d}
        return {"d": d, "score": got["score"], "status": "done"}
    if do == "next" and st == "baseline" and d.get("baseline"):
        return {"stage": "skills", "d": d}
    if do == "skill" and st == "skills":
        made, k = kept(t, lang, "skills"), x.get("key")
        if not made or k not in SKILLS:
            raise MasarkError("Unknown skill.", status_code=422)
        text = said(x.get("text"), 20)
        got = mark([{"q": made[k]["task"], "expect": f"{SKILLS[k][0]} Used on this very lesson, correct in its facts. An outline of what one would say is worth less than the words themselves.",
                     "answer": text}], about=about, lang=lang)[0]
        old = (d.get("skills") or {}).get(k) or {}
        d["skills"] = {**(d.get("skills") or {}), k: {**got, "text": text, "tries": old.get("tries", 0) + 1, "best": max(got["score"], old.get("best", 0))}}
        return {"d": d}
    if do == "next" and st == "skills":
        if any(k not in (d.get("skills") or {}) for k in SKILLS):
            raise MasarkError("Try all six skills first.", status_code=409)
        return {"stage": "example", "d": d}
    if do == "compare" and st == "example":
        made = kept(t, lang, "example")
        text = said(x.get("text"), 40)
        base = d["baseline"]
        got = mark([{"q": "Compare the model lesson with your own first explanation: what does it do that yours did not, why does that help a student, and what will you change?",
                     "expect": "Names at least two specific differences that are really there, says why each one helps students, and one concrete change. The model lesson: "
                               + json.dumps([{"title": s["title"], "why": s["why"]} for s in made["sections"]], ensure_ascii=False)
                               + " What was found in their first explanation: " + json.dumps([p["say"] for p in base["problems"]], ensure_ascii=False),
                     "answer": text}], about=about, lang=lang)[0]
        d["compare"] = {**got, "text": text}
        return {"d": d}
    if do == "next" and st == "example" and d.get("compare"):
        return {"stage": "sections", "d": d}
    if do == "section" and st == "sections":
        secs, i = kept(t, lang, "example")["sections"], x.get("index")
        done = d.get("sections") or {}
        if i is None or not 0 <= i < len(secs) or any(not _passed(done.get(str(k))) for k in range(i)):
            raise MasarkError("Teach the sections in order.", status_code=409)
        text = said(x.get("text"), 100, 9000)
        got = rubric.judge(text, about=f"{about} The section: {secs[i]['title']}. Its goal: {secs[i]['goal']}", lang=lang, seconds=x["seconds"], whole=False)
        old = done.get(str(i)) or {}
        d["sections"] = {**done, str(i): {**got, "text": text, "tries": old.get("tries", 0) + 1, "best": max(got["score"], old.get("best", 0))}}
        return {"d": d}
    if do == "next" and st == "sections":
        if any(not _passed((d.get("sections") or {}).get(str(i))) for i in range(len(kept(t, lang, "example")["sections"]))):
            raise MasarkError("Teach every section first.", status_code=409)
        return {"stage": "final", "d": d}
    raise MasarkError("This step is not open now.", status_code=409)


def _passed(x: dict | None) -> bool:
    """Good enough, or tried so often that going on helps more."""
    return bool(x) and (x["best"] >= TRY_PASS or x["tries"] >= TRIES)


def view(t: dict, r: dict) -> dict:
    """What the page of this stage needs. The other stages stay readable."""
    d, lang = r["d"], r["lang"]
    at = STAGES.index(r["stage"])
    out: dict = {"stages": list(STAGES), "baseline": d.get("baseline")}
    made = kept(t, lang, "skills") if at >= 1 else None
    if made:
        out["skills"] = [{"key": k, **made[k], "done": (d.get("skills") or {}).get(k), "weak_one": n < 3 and _min(d, k) <= 2, "animation": _drawn(k, lang)}
                         for n, k in enumerate(d["order"])]
    ex = kept(t, lang, "example") if at >= 2 else None
    if ex:
        out["example"] = ex["sections"]
        out["compare"] = d.get("compare")
    if ex and at >= 3:
        done = d.get("sections") or {}
        out["sections"] = [{"title": s["title"], "goal": s["goal"], "done": done.get(str(i)), "passed": _passed(done.get(str(i))),
                            "open": all(_passed(done.get(str(k))) for k in range(i))} for i, s in enumerate(ex["sections"])]
    out["final"] = d.get("final")
    return out


def _min(d: dict, k: str) -> int:
    return min(d["baseline"]["marks"].get(c, rubric.LEVELS) for c in SKILLS[k][1])


def _drawn(k: str, lang: str) -> dict:
    return animation.build({"kind": "skill", "params": {"name": k}, "say": SAY[k][0 if lang == "ar" else 1]})


SAY = {
    "hook": (["أول دقيقة: لو بدأت بالعنوان والتعريف، الفصل بينام.", "ابدأ بسؤال أو موقف غريب إجابته جوه الدرس.", "دلوقتي هم اللي عايزين يعرفوا، والدرس بقى إجابة لسؤالهم."],
             ["The first minute: start with the title and the definition, and the class falls asleep.", "Start with a question or a surprise whose answer is inside the lesson.", "Now they want to know, and the lesson answers their own question."]),
    "simplify": (["الفكرة كلها مرة واحدة بتبقى كركبة في دماغ الطالب.", "فكها لخطوات صغيرة، كل خطوة فيها فكرة واحدة.", "كلام بسيط الأول، وبعده المصطلح. كده يمشي معاك للآخر."],
                 ["The whole idea at once is a tangle in the student's head.", "Undo it into small steps with one idea in each.", "Simple words first, the term after. Now they can follow to the end."]),
    "analogy": (["ابدأ بحاجة الطالب عارفها كويس من حياته.", "حط جنبها الحاجة الجديدة اللي بتشتغل بنفس الطريقة.", "قول مين هنا قصاد مين هناك، وقول كمان التشبيه بيقف فين."],
                ["Start with something the student knows well.", "Put the new thing next to it, the one that works the same way.", "Say what stands for what, and also where the comparison stops."]),
    "story": (["واحد عنده هدف، وده يخلينا نمشي معاه.", "بتقابله مشكلة، واللي يعرفه مش كفاية يحلها.", "فكرة الدرس هي اللي بتحلها، فبتفضل في الدماغ."],
              ["Somebody wants something, so we walk along.", "A problem comes, and what they know is not enough.", "The idea of the lesson solves it, and that is why it stays."]),
    "question": (["اسأل سؤال يخليهم يفكروا، مش \"فاهمين؟\".", "استنى شوية. السكوت ده وقت التفكير.", "الإجابات بتوريك مين فهم ومين محتاج طريقة تانية."],
                 ["Ask something that makes them think, not \"do you understand?\".", "Wait a little. This silence is the time to think.", "The answers show who understood and who needs another way."]),
    "scaffold": (["الدرس سلم: كل درجة قايمة على اللي قبلها.", "في الأول اطلع معاهم وساعدهم في كل درجة.", "بعدها قلل المساعدة لحد ما يوصلوا لوحدهم."],
                 ["A lesson is a staircase: every step stands on the one before.", "At first climb with them and help on every step.", "Then help less and less, until they get there alone."]),
}
