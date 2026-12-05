"""
Deterministic scheduler. Pure code, no AI, no I/O: every hard rule is enforced HERE so the
plan is correct whatever the language model says.

Rules (all guaranteed):
  * nothing is placed before its lecture exists (available_from) or before `plan_from`
  * a day's tasks never exceed its budget (an off day holds nothing). The only exception: a task
    longer than the whole budget may take an otherwise empty day alone, so big lectures are never starved
  * homework of an online lecture is placed after (or right after, same day) its watch task
  * within a subject, earlier lectures come before later ones
  * tasks nearest to (or past) their deadline are chosen first; overdue work comes first of all
  * a single subject does not take over a day while others wait (soft penalty)
  * the work is SPREAD over the week: each study day takes only its fair share of what is left
    (left work x its share of the left study time), so the student gets a few tasks every day
    instead of a packed first few days and an empty rest of the week. Only work due that same day
    may go above the share (never above the day's budget).
What does not fit is returned as `unscheduled` (never silently dropped).
"""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

from app.services.planner.types import EngineResult, Placement, PlanInputs, SubjectCtx, WorkItem

import math

MAX_TASKS_PER_DAY = 8
SAME_SUBJECT_SOFT_LIMIT_MIN = 60
SHARE_SLACK_MIN = 10          # a day may go this much over its fair share to fit a task


def priority(item: WorkItem, day: date, ctx: SubjectCtx, used_today: int) -> float:
    s = ctx.weight * (10 + 6 * ctx.backlog_rank)
    if item.due is not None:
        delta = (item.due - day).days
        if delta < 0:
            s += 1000 + 10 * -delta          # overdue: before everything else
        else:
            s += 200 / (1 + delta)           # due today 200, tomorrow 100, in 2 days 67 ...
    if ctx.exam is not None:
        days_to_exam = (ctx.exam - day).days
        if 0 <= days_to_exam <= 14:
            s += 80 * (1 - days_to_exam / 14)
        elif days_to_exam < 0:
            s -= 50                          # exam already happened
    if ctx.difficulty:
        s += (ctx.difficulty - 3) * 5
    s -= 30 * max(0, used_today - SAME_SUBJECT_SOFT_LIMIT_MIN) / 60
    s -= item.number * 0.01                  # tie-break: earlier lectures first
    return s


def schedule(inp: PlanInputs) -> EngineResult:
    days = [inp.plan_from + timedelta(days=i) for i in range((inp.week_end - inp.plan_from).days + 1)]
    free = {
        d: max(0, inp.budgets.get(d, 0) - inp.locked_minutes.get(d, 0) - inp.reserved.get(d, 0))
        for d in days
    }

    def ordered(kind: str) -> dict[str, list[WorkItem]]:
        q: dict[str, list[WorkItem]] = {}
        for it in sorted((i for i in inp.items if i.kind == kind), key=lambda i: (i.number, i.available_from)):
            q.setdefault(it.subject_slug, []).append(it)
        return q

    watch_q, hw_q = ordered("watch"), ordered("homework")
    watched = set(inp.watched_ready)          # lectures whose watch task is done or already placed
    placements: list[Placement] = []
    used = Counter()

    def left_work() -> tuple[int, int]:
        items = [i for q in (watch_q, hw_q) for its in q.values() for i in its]
        return sum(i.minutes for i in items), len(items)

    for k, day in enumerate(days):
        if inp.budgets.get(day, 0) <= 0:
            continue
        # this day's fair share of what is left, by its part of the study time left in the week
        work_left, tasks_left = left_work()
        free_left = sum(free[d] for d in days[k:])
        part = free[day] / free_left if free_left else 1.0
        share = min(free[day], math.ceil(work_left * part) + SHARE_SLACK_MIN)
        task_share = min(MAX_TASKS_PER_DAY, max(1, math.ceil(tasks_left * part)))
        share_left = share
        today_subject = Counter()
        placed_today = 0
        while True:
            cands: list[WorkItem] = []
            for slug in inp.subjects:
                w = next((i for i in watch_q.get(slug, []) if i.available_from <= day), None)
                if w:
                    cands.append(w)
                h = next((i for i in hw_q.get(slug, [])
                          if i.available_from <= day and (not i.needs_watch or (i.lecture_id, "watch") in watched)), None)
                if h:
                    cands.append(h)
            # fits the day's share (or, when due that day, the day's free time), or is the
            # first task of an otherwise empty day
            first_on_open_day = placed_today == 0 and inp.locked_minutes.get(day, 0) == 0

            def urgent(c: WorkItem) -> bool:  # due today: it cannot wait for tomorrow's share
                return c.due is not None and c.due == day

            def fits(c: WorkItem) -> bool:
                if first_on_open_day:
                    return True
                if c.minutes > free[day]:
                    return False
                within_share = c.minutes <= share_left and placed_today < task_share
                # a study day always gets at least one task when one fits its free time
                return within_share or placed_today == 0 or (urgent(c) and placed_today < MAX_TASKS_PER_DAY)

            fitting = [c for c in cands if fits(c)]
            if not fitting:
                break
            best = max(fitting, key=lambda c: priority(c, day, inp.subjects[c.subject_slug], today_subject[c.subject_slug]))
            (watch_q if best.kind == "watch" else hw_q)[best.subject_slug].remove(best)
            if best.kind == "watch":
                watched.add((best.lecture_id, "watch"))
            free[day] = max(0, free[day] - best.minutes)
            share_left -= best.minutes
            used[day] += best.minutes
            today_subject[best.subject_slug] += best.minutes
            placed_today += 1
            placements.append(Placement(item=best, day=day, late=bool(best.due and day > best.due)))

    left = [i for q in (watch_q, hw_q) for items in q.values() for i in items]
    left.sort(key=lambda i: (i.due or date.max, i.subject_name, i.number, i.kind != "watch"))
    return EngineResult(placements=placements, unscheduled=left, used=dict(used))
