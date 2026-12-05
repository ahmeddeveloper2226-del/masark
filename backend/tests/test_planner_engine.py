import random
from datetime import date, timedelta

from app.services.planner import engine
from app.services.planner.types import PlanInputs, SubjectCtx, WorkItem

D0 = date(2026, 12, 5)  # Saturday


def item(sub, num, kind, minutes=45, avail=D0, due=None, needs_watch=False, lid=None):
    return WorkItem(enrollment_id=f"e_{sub}", lecture_id=lid or f"{sub}{num}", subject_slug=sub, subject_name=sub.title(),
                    lecture_title=f"{sub} {num}", number=num, kind=kind, minutes=minutes, available_from=avail,
                    due=due, needs_watch=needs_watch)


def inputs(items, budgets, **kw):
    subs = {}
    for it in items:
        subs.setdefault(it.subject_slug, SubjectCtx(slug=it.subject_slug, name=it.subject_name))
    for it in items:
        subs[it.subject_slug].backlog_minutes += it.minutes
    big = max(c.backlog_minutes for c in subs.values())
    for c in subs.values():
        c.backlog_rank = c.backlog_minutes / big
    days = sorted(budgets)
    return PlanInputs(plan_from=days[0], week_end=days[-1], budgets=budgets, items=items, subjects=subs, **kw)


def week(minutes_each=180, off=()):
    return {D0 + timedelta(days=i): (0 if i in off else minutes_each) for i in range(7)}


def lecture(sub, n, avail=D0, due=None, watch=45, hw=30):
    return [item(sub, n, "watch", watch, avail, due), item(sub, n, "homework", hw, avail, due, needs_watch=True)]


def check_invariants(inp, res):
    per_day = {}
    watch_day = {}
    for p in res.placements:
        per_day.setdefault(p.day, []).append(p)
        assert p.day >= inp.plan_from and p.day >= p.item.available_from
        assert inp.budgets[p.day] > 0, "nothing on an off day"
        if p.item.kind == "watch":
            watch_day[p.item.lecture_id] = (p.day, res.placements.index(p))
    for day, ps in per_day.items():
        total = sum(p.item.minutes for p in ps)
        free = inp.budgets[day] - inp.locked_minutes.get(day, 0) - inp.reserved.get(day, 0)
        assert total <= max(free, 0) or (len(ps) == 1), f"{day} over budget"
    for p in res.placements:
        if p.item.kind == "homework" and p.item.needs_watch:
            wd, widx = watch_day[p.item.lecture_id]
            assert (wd, widx) <= (p.day, res.placements.index(p)), "homework before its watch"
    # within a subject and kind, an earlier lecture that was already available is never skipped
    placed_idx = {(p.item.lecture_id, p.item.kind): i for i, p in enumerate(res.placements)}
    for b in res.placements:
        for a in inp.items:
            if (a.subject_slug == b.item.subject_slug and a.kind == b.item.kind and a.number < b.item.number
                    and a.available_from <= b.day):
                bi = placed_idx[(b.item.lecture_id, b.item.kind)]
                if a.kind == "homework" and a.needs_watch and placed_idx.get((a.lecture_id, "watch"), 10**9) > bi:
                    continue  # its homework could not be done yet: the lecture is not watched
                assert (a.lecture_id, a.kind) in placed_idx, "earlier lecture skipped"
                assert placed_idx[(a.lecture_id, a.kind)] < placed_idx[(b.item.lecture_id, b.item.kind)]


def test_budget_off_days_and_order():
    items = lecture("phy", 1) + lecture("phy", 2) + lecture("math", 1) + lecture("math", 2)
    inp = inputs(items, week(120, off=(1,)))
    res = engine.schedule(inp)
    check_invariants(inp, res)
    assert not res.unscheduled
    assert all(p.day != D0 + timedelta(days=1) for p in res.placements)
    nums = [p.item.number for p in res.placements if p.item.subject_slug == "phy" and p.item.kind == "watch"]
    assert nums == sorted(nums)


def test_homework_never_before_its_watch_even_when_homework_is_urgent():
    due = D0
    items = [item("phy", 1, "watch", 60, D0, due), item("phy", 1, "homework", 30, D0, due, needs_watch=True)]
    res = engine.schedule(inputs(items, week(180)))
    kinds = [p.item.kind for p in res.placements]
    assert kinds == ["watch", "homework"] and res.placements[0].day == res.placements[1].day == D0


def test_overdue_first_then_nearest_deadline():
    overdue = item("chem", 1, "homework", 30, D0 - timedelta(days=5), D0 - timedelta(days=1))
    soon = item("phy", 1, "homework", 30, D0, D0 + timedelta(days=1))
    later = item("math", 1, "homework", 30, D0, D0 + timedelta(days=6))
    res = engine.schedule(inputs([later, soon, overdue], {D0: 60, D0 + timedelta(days=1): 60}))
    order = [p.item.subject_slug for p in res.placements]
    assert order[:2] == ["chem", "phy"] and order[2:] == ["math"] or order == ["chem", "phy", "math"]
    assert res.placements[0].day == D0 and res.placements[0].late is True   # overdue by definition


def test_not_before_lecture_exists():
    future = D0 + timedelta(days=3)
    res = engine.schedule(inputs(lecture("phy", 1, avail=future), week(180)))
    assert min(p.day for p in res.placements) == future


def test_overflow_and_unscheduled_are_reported_not_dropped():
    items = lecture("a", 1, watch=90, hw=60) + lecture("b", 1, watch=90, hw=60)
    res = engine.schedule(inputs(items, {D0: 120, D0 + timedelta(days=1): 60}))
    placed = {(p.item.lecture_id, p.item.kind) for p in res.placements}
    left = {(i.lecture_id, i.kind) for i in res.unscheduled}
    assert placed | left == {(i.lecture_id, i.kind) for i in items} and not (placed & left)
    assert left, "120+60 minutes cannot hold 300 minutes of work"


def test_task_longer_than_budget_can_take_an_empty_day_alone():
    res = engine.schedule(inputs([item("a", 1, "watch", 150)], {D0: 120}))
    assert len(res.placements) == 1 and not res.unscheduled


def test_locked_and_reserved_minutes_reduce_capacity():
    items = [item("a", 1, "homework", 60), item("a", 2, "homework", 60)]
    res = engine.schedule(inputs(items, {D0: 120, D0 + timedelta(days=1): 120},
                                 locked_minutes={D0: 60}, reserved={D0: 0}))
    assert [p.day for p in res.placements] == [D0, D0 + timedelta(days=1)]


def test_one_subject_does_not_hog_a_day():
    items = [item("a", n, "homework", 45) for n in range(1, 6)] + [item("b", 1, "homework", 45)]
    res = engine.schedule(inputs(items, {D0: 180}))
    subjects_today = [p.item.subject_slug for p in res.placements]
    assert "b" in subjects_today[:3]       # b is interleaved, not left until after all of a


def test_exam_boosts_subject_when_nothing_else_differs():
    a, b = item("a", 1, "homework", 60), item("b", 1, "homework", 60)
    inp = inputs([a, b], {D0: 60})
    inp.subjects["b"].exam = D0 + timedelta(days=2)
    res = engine.schedule(inp)
    assert res.placements[0].item.subject_slug == "b"


def test_randomised_invariants():
    rng = random.Random(7)
    for _ in range(200):
        items = []
        for sub in rng.sample(["a", "b", "c", "d"], rng.randint(1, 4)):
            for n in range(1, rng.randint(2, 6)):
                av = D0 + timedelta(days=rng.randint(0, 4))
                due = av + timedelta(days=rng.randint(1, 5)) if rng.random() < 0.7 else None
                online = rng.random() < 0.8
                if online:
                    items.append(item(sub, n, "watch", rng.choice([30, 45, 60, 90]), av, due))
                items.append(item(sub, n, "homework", rng.choice([15, 30, 45]), av, due, needs_watch=online))
        budgets = {D0 + timedelta(days=i): rng.choice([0, 60, 120, 180, 300]) for i in range(7)}
        inp = inputs(items, budgets)
        res = engine.schedule(inp)
        check_invariants(inp, res)
        assert len(res.placements) + len(res.unscheduled) == len(items)


def test_reason_badges():
    from app.services.planner.service import _reason
    today = D0
    ctx = SubjectCtx(slug="a", name="A")
    past = item("a", 1, "homework", due=today - timedelta(days=2))
    assert _reason(past, today, ctx, True, today) == "overdue"          # was already past due
    soon = item("a", 2, "homework", due=today + timedelta(days=1))
    assert _reason(soon, today, ctx, False, today) == "due_soon"
    missed = item("a", 3, "homework", due=today + timedelta(days=2))
    assert _reason(missed, today + timedelta(days=3), ctx, True, today) == "late"
    assert _reason(item("a", 4, "homework"), today, ctx, False, today) is None


def test_work_is_spread_over_the_whole_week_not_packed_into_the_first_days():
    # 6 lectures (12 tasks, 450 min) and 5 h every day: the old engine filled Sat + Sun and left the rest empty
    items = [x for n in range(1, 4) for x in lecture("phy", n)] + [x for n in range(1, 4) for x in lecture("math", n)]
    inp = inputs(items, week(300, off=(6,)))
    res = engine.schedule(inp)
    check_invariants(inp, res)
    per_day = {}
    for p in res.placements:
        per_day.setdefault(p.day, []).append(p)
    assert not res.unscheduled
    assert len(per_day) == 6, "every study day gets some work"
    assert max(len(v) for v in per_day.values()) <= 3
    assert max(sum(p.item.minutes for p in v) for v in per_day.values()) <= 120


def test_work_due_today_may_go_over_the_share():
    items = [item("a", 1, "homework", 60, D0, D0), item("b", 1, "homework", 60, D0, D0)]
    res = engine.schedule(inputs(items, week(180)))
    assert [p.day for p in res.placements] == [D0, D0]
