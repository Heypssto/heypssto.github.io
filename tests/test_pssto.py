import asyncio
import json
from datetime import date, timedelta

import pytest

import account
import applications
import contact
import courses
import fit
import freetime
import guide
import notify
import papers
import picks
import planner
import route
import signin
import storage
import wrapped
import voices

TODAY = date(2026, 12, 27)
DEADLINE = date(2027, 1, 15)
ITEM = {"id": "a", "title": "Test", "type": "University", "kind": "University",
        "fields": ["Creative Writing"], "where": ["Canada"], "deadline": "2027-01-15",
        "ages": [16, 18], "group": None, "who_can": "Test",
        "steps": [{"text": "Early", "days_before": 30},
                  {"text": "Later", "days_before": 5},
                  {"text": "Fixed", "date": "2027-02-15"}]}


def make_item(**changes):
    return {**ITEM, **changes}


# ---------- opportunities ----------

def test_find_uses_every_filter():
    fashion = make_item(id="b", fields=["Fashion & Beauty"], type="Chances", where=[])
    items = [ITEM, fashion]

    def ids(**filters):
        return [item["id"] for item in planner.find_opportunities(items, TODAY, **filters)]

    assert ids() == ["a", "b"]
    assert ids(field="Creative Writing") == ["a"]
    assert ids(type_name="Chances") == ["b"]
    assert ids(region="UK") == ["b"]  # worldwide is always shown
    assert ids(field="Creative Writing", type_name="Chances") == []


def test_age_and_degree_filters():
    grown_up = make_item(id="b", ages=[18, None], degrees=["Master"])
    unknown = make_item(id="c", ages=None, group="Everyone")
    items = [ITEM, grown_up, unknown]

    def ids(**filters):
        return [item["id"] for item in planner.find_opportunities(items, TODAY, **filters)]

    assert ids() == ["a", "b", "c"]
    assert ids(age=16) == ["a", "c"]
    assert ids(age=18) == ["a", "b", "c"]
    assert ids(age=25) == ["b", "c"]
    assert ids(degree="Master") == ["b"]
    assert [planner.who_text(item) for item in items] == [
        "Ages 16 to 18", "Ages 18 and up", "Everyone"]
    assert planner.who_text(make_item(ages=[None, 18])) == "Up to age 18"


def test_region_age_and_words():
    france = make_item(id="fr", where=["France"], ages=None, audience=["Working people"])
    items = [ITEM, france]

    def ids(**filters):
        return [item["id"] for item in planner.find_opportunities(items, TODAY, **filters)]

    assert ids(region="Europe") == ["fr"]
    assert ids(region="Canada") == ["a"]
    assert ids(age=15) == []  # that one is for people who work
    assert ids(words="france uni") == ["fr"]
    assert ids(words="dance") == []


def test_private_filters():
    item = make_item(flags=["Free"], passport={"citizens": ["FI", "SE"]}, animals="touch",
                     diet="alcohol", **{"for": ["Women"]})
    filters = storage.empty_filters()
    assert planner.matches_filters(item, filters)
    assert planner.matches_filters(item, {**filters, "flags": ["Free"], "passport": "FI"})
    assert not planner.matches_filters(item, {**filters, "passport": "IR"})
    assert not planner.matches_filters(item, {**filters, "for": ["Refugees"]})
    assert not planner.matches_filters(item, {**filters, "no_animals": True})
    assert not planner.matches_filters(make_item(level="A2-B2"), {**filters, "level": "C1"})
    assert planner.matches_filters(make_item(level="A2-B2"), {**filters, "level": "B2"})
    assert not planner.matches_filters(item, {**filters, "no_alcohol": True})
    assert planner.matches_filters(ITEM, {**filters, "passport": "IR"})  # we don't know a no


def test_open_or_later():
    sure = make_item(deadline=None, opens="2027-09-01", opens_sure=True)
    guess = make_item(deadline=None, opens="2027-09-01", closed=True)
    assert planner.is_later(sure, TODAY) and planner.later_text(sure, TODAY) == "Opens 1 Sep"
    assert planner.later_text(guess, TODAY) == "Usually opens around September 2027"
    assert not planner.is_later(sure, date(2027, 9, 1))  # the day is here
    assert planner.is_later(guess, date(2027, 9, 2))  # nobody checked it yet
    assert planner.is_later(make_item(deadline="2026-12-01"), TODAY)
    assert not planner.is_later(ITEM, TODAY)


def test_find_puts_closed_ones_last():
    old = make_item(id="old", deadline="2026-12-01")
    no_date = make_item(id="no date", deadline=None)
    found = planner.find_opportunities([old, no_date, ITEM], TODAY)
    assert [item["id"] for item in found] == ["a", "no date", "old"]


def test_favorite_fields_come_first():
    assert planner.get_fields() == planner.FIELDS
    assert planner.get_fields(["Science", "Medicine"])[:3] == [
        "Science", "Medicine", "Fashion & Beauty"]


def test_red_notes_come_first():
    notes = [{"level": "good", "text": "Paid"}, {"level": "stop", "text": "UK only"},
             {"level": "careful", "text": "Costs money"}]
    assert [note["text"] for note in planner.get_notes(make_item(notes=notes))] == [
        "UK only", "Costs money", "Paid"]
    assert planner.get_notes(ITEM) == []


def test_old_science_field_becomes_two():
    plan = {"saved": {}, "favorites": ["Writing", "Science & Tech", "Science"]}
    new_plan = storage.update_old_plan(plan, [])
    assert new_plan["favorites"] == ["Creative Writing", "Science", "Engineering & Coding"]


def test_days_left_text():
    assert planner.days_left_text(TODAY, TODAY) == "Today!"
    assert planner.days_left_text(TODAY + timedelta(days=1), TODAY) == "Tomorrow!"
    assert planner.days_left_text(TODAY + timedelta(days=9), TODAY) == "9 days left"
    assert planner.days_left_text(TODAY - timedelta(days=1), TODAY) == "Closed"
    assert planner.days_left_text(None, TODAY) == "Date varies"


# ---------- steps ----------

def test_timeline_order_and_late_step():
    steps = planner.make_steps(ITEM) + [storage.own_step("Mine")]
    rows = planner.timeline(steps, DEADLINE, TODAY)
    assert [row["text"] for row in rows] == ["Early", "Later", "Deadline", "Fixed", "Mine"]
    assert rows[0]["date"] == TODAY and rows[0]["late"]
    assert rows[1]["date"] == date(2027, 1, 10) and not rows[1]["late"]


def test_steps_without_a_deadline_have_no_date():
    rows = planner.timeline(planner.make_steps(ITEM), None, TODAY)
    assert [row["text"] for row in rows] == ["Fixed", "Early", "Later"]
    assert rows[1]["date"] is None


def test_own_step_date_wins_over_counting_back():
    steps = planner.make_steps(ITEM)
    steps[1]["date"] = "2027-01-02"
    assert planner.step_date(steps[1], DEADLINE) == date(2027, 1, 2)


def test_changing_a_copy_does_not_change_the_original():
    steps = planner.make_steps(ITEM)
    storage.rename_step(steps[0], "Changed")
    storage.rename_step(steps[1], "   ")
    assert steps[0]["text"] == "Changed" and steps[1]["text"] == "Later"
    assert ITEM["steps"][0]["text"] == "Early"


def test_going_back_to_the_original_list():
    steps = planner.make_steps(ITEM)
    steps[1]["done"] = True
    steps[1]["date"] = "2027-01-02"
    del steps[0]
    steps.append(storage.own_step("Mine"))
    fresh = planner.original_steps(ITEM, steps)
    assert [step["text"] for step in fresh] == ["Early", "Later", "Fixed", "Mine"]
    assert fresh[1]["done"] and fresh[1]["date"] is None


def test_score_is_ten_only_when_all_is_done():
    plan = storage.empty_plan()
    storage.save_opportunity(plan, ITEM)
    steps = plan["saved"]["a"]["steps"]
    assert planner.score(plan) == 0
    steps[0]["done"] = True
    assert planner.score(plan) == 3
    assert planner.count_done(plan) == (1, 3)
    for step in steps:
        step["done"] = True
    assert planner.score(plan) == 10


def test_place_goes_from_ten_to_one():
    plan = storage.empty_plan()
    storage.save_opportunity(plan, ITEM)
    steps = plan["saved"]["a"]["steps"]
    places = [planner.place(plan)]
    for step in steps:
        step["done"] = True
        places.append(planner.place(plan))
    assert places == [10, 7, 4, 1]


def test_progress_and_next_step():
    steps = planner.make_steps(ITEM)
    steps[0]["done"] = True
    assert planner.progress(steps) == 1 / 3
    assert planner.next_step(planner.timeline(steps, DEADLINE, TODAY))["text"] == "Later"
    assert planner.progress([]) == 0
    assert planner.next_step([]) is None


# ---------- calendar ----------

def test_calendar_is_sorted_and_birthdays_repeat():
    plan = storage.empty_plan()
    storage.save_opportunity(plan, ITEM)
    storage.add_event(plan, "Exam", date(2026, 12, 30))
    storage.add_event(plan, "Birthday", date(2005, 3, 4), repeat="year")
    entries = planner.calendar_entries([ITEM], [], plan, TODAY)
    days = [entry["date"] for entry in entries]
    assert days == sorted(days) and len(entries) == 6
    assert entries[-1]["date"] == date(2027, 3, 4)


def test_next_time():
    def find(start, repeat):
        return planner.next_time({"date": start, "repeat": repeat}, TODAY)

    assert find("2000-12-27", "year") == TODAY
    assert find("2000-12-26", "year") == date(2027, 12, 26)
    assert find("2004-02-29", "year") == date(2027, 2, 28)
    assert find("2026-12-22", "week") == date(2026, 12, 29)
    assert find("2026-11-05", "month") == date(2027, 1, 5)
    assert find("2027-03-01", "week") == date(2027, 3, 1)  # not before it starts
    assert find("2026-12-01", None) == date(2026, 12, 1)


def test_a_repeating_date_fills_the_month():
    plan = storage.empty_plan()
    storage.add_event(plan, "Dance class", date(2026, 12, 29), "week")
    storage.add_event(plan, "Rent", date(2026, 12, 31), "month")
    storage.add_event(plan, "Exam", date(2027, 2, 10))
    entries = planner.calendar_entries([], [], plan, TODAY)
    assert len(entries) == 3  # each one once in "Coming up"

    def days(title, year, month):
        return [entry["date"].day for entry in planner.month_entries(entries, plan, year, month)
                if entry["text"] == title and entry["date"].month == month]

    assert days("Dance class", 2026, 12) == [29]
    assert days("Dance class", 2027, 2) == [2, 9, 16, 23]
    assert days("Rent", 2027, 2) == [28]
    assert days("Exam", 2027, 2) == [10]


def test_old_yearly_dates_still_repeat(tmp_path):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps({"saved": {}, "events": [
        {"title": "Birthday", "date": "2027-03-04", "yearly": True}]}))
    event = storage.load_plan(str(path))["events"][0]
    assert event == {"title": "Birthday", "date": "2027-03-04", "repeat": "year"}


def test_free_days():
    plan = storage.empty_plan()
    storage.paint_days(plan, date(2027, 6, 1), date(2027, 6, 30))
    storage.paint_days(plan, date(2027, 6, 1), date(2027, 6, 30))
    assert len(plan["free"]) == 1
    storage.paint_days(plan, date(2027, 7, 3), date(2027, 7, 1), "maybe")  # the wrong way round
    storage.paint_days(plan, date(2027, 6, 10), date(2027, 6, 12), "busy")
    kinds = [freetime.kind_on(date(2027, 6, day), plan["free"]) for day in (9, 10, 12, 13)]
    assert kinds == ["free", "busy", "busy", "free"]
    assert planner.fits_free_days({"start": "2027-06-20", "end": "2027-07-02"}, plan["free"])
    assert not planner.fits_free_days({"start": "2027-06-05", "end": "2027-06-20"}, plan["free"])
    assert not planner.fits_free_days(ITEM, plan["free"])
    storage.paint_days(plan, date(2027, 1, 1), date(2027, 12, 31), None)
    assert plan["free"] == []


def test_free_time_page():
    months = freetime.next_months(date(2026, 12, 30), 12)
    assert months[0] == (2026, 12) and months[-1] == (2027, 11)
    file = freetime.make_pdf("Zoé (test)", [], months, TODAY)
    assert file.startswith(b"%PDF") and b"December 2026" in file
    assert freetime.can_print("Zoé") and not freetime.can_print("عسل")


def test_watching_an_opening():
    item = make_item(deadline=None, opens="2027-09-01", opens_sure=True)
    plan = storage.empty_plan()
    storage.toggle_watch(plan, item)
    assert storage.news_about_watched(plan, [item], TODAY) == []
    [message] = notify.make_messages([item], [], plan, TODAY)
    assert message["day"] == date(2027, 9, 1) and "open" in message["title"]
    assert storage.news_about_watched(plan, [item], date(2027, 9, 1)) == [item]
    storage.stop_watching(plan, item)
    assert storage.news_about_watched(plan, [item], date(2027, 9, 1)) == []


def test_papers_remind_early_and_stay_on_the_phone():
    plan = storage.empty_plan()
    papers.add_paper(plan, "Residence permit", "Residence permit", date(2027, 6, 30))
    papers.add_paper(plan, "Residence permit", "Residence permit", date(2027, 7, 30))
    assert len(plan["papers"]) == 1
    days = [message["day"] for message in notify.make_messages([], [], plan, TODAY)]
    assert days[0] == date(2027, 4, 1) and days[-1] == date(2027, 7, 30)
    sent = storage.for_account(plan)
    assert not {"papers", "filters", "parent_ok"} & set(sent)


def test_emails_are_ready():
    link = contact.report_link({"id": "a", "title": "Film & Friends?"}, "They asked for money")
    assert link.startswith("mailto:heypssto%2Breport@gmail.com?subject=Report%3A%20Film%20%26")
    assert "\n" not in link and "+" not in contact.opening_link()


def test_waiting_asks_again_after_three_days():
    plan = storage.empty_plan()
    assert not storage.add_waiting(plan, " ", TODAY)
    storage.add_waiting(plan, "Interview", TODAY)
    assert planner.waiting_to_ask(plan, TODAY) == []
    assert len(planner.waiting_to_ask(plan, TODAY + timedelta(days=3))) == 1


# ---------- saving ----------

def test_plan_survives_saving(tmp_path):
    path = str(tmp_path / "plan.json")
    plan = storage.empty_plan()
    storage.save_opportunity(plan, ITEM)
    assert storage.add_step(plan["saved"]["a"], " Passport ")
    assert not storage.add_step(plan["saved"]["a"], "  ")
    storage.save_plan(path, plan)
    assert storage.load_plan(path, [ITEM]) == plan


def test_broken_files_give_empty_plan_and_backup(tmp_path):
    for content in ("not json", "[]", "{}"):
        path = tmp_path / "plan.json"
        path.write_text(content)
        assert storage.load_plan(str(path)) == storage.empty_plan()
        assert (tmp_path / "plan.json.broken").exists()


def test_plan_from_the_first_version_still_works(tmp_path):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps({
        "saved": {"a": {"done": ["Later", "Mine"], "extra": ["Mine"], "deadline": "2027-02-01"}},
        "events": [{"title": "Exam", "date": "2027-01-05"}]}))
    plan = storage.load_plan(str(path), [ITEM])
    steps = plan["saved"]["a"]["steps"]
    assert [step["text"] for step in steps if step["done"]] == ["Later", "Mine"]
    assert plan["saved"]["a"]["deadline"] == "2027-02-01"
    assert plan["events"][0]["repeat"] is None and plan["free"] == []


def test_old_country_and_writing_are_renamed(tmp_path):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps({"saved": {}, "country": "Switzerland",
                                "favorites": ["Writing", "Acting"]}))
    plan = storage.load_plan(str(path))
    assert plan["region"] == "Europe" and "country" not in plan
    assert plan["favorites"] == ["Creative Writing", "Performing Arts"]
    assert plan["met"] is False


def test_east_asia_becomes_anywhere(tmp_path):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps({"saved": {}, "region": "East Asia"}))
    assert storage.load_plan(str(path))["region"] == "All"


def test_real_data_is_complete():
    items = planner.load_opportunities("data/opportunities.json")
    ids = [item["id"] for item in items]
    assert len(ids) == len(set(ids))
    for item in items:
        assert item["type"] in planner.TYPES and len(item["fields"]) > 0
        assert set(item["fields"]) <= set(planner.FIELDS + [planner.ANY_FIELD])
        for note in planner.get_notes(item):
            assert note["level"] in planner.NOTE_LEVELS and note["text"]
        assert item.get("link", "http").startswith("http")
        assert planner.who_text(item) and planner.where_text(item)
        assert set(item.get("degrees", [])) <= set(planner.DEGREES)
        assert set(item.get("flags", [])) <= set(planner.FLAGS)
        words = " ".join(note["text"] for note in item["notes"]).lower()
        assert "Free" not in item.get("flags", []) or "fees for others" not in words
        planner.to_date(item["deadline"])
        planner.to_date(item["checked"])
        assert len(planner.make_steps(item)) > 0


# ---------- courses ----------

COURSE = {"id": "c", "title": "Course", "fields": ["Writing"], "hours": 12, "finish_by": None}


def test_course_plan_uses_the_chosen_days():
    made = courses.make_course_plan(COURSE, [3, 1], 3, TODAY)  # TODAY is a Sunday
    assert [one["date"] for one in made["sessions"][:3]] == [
        "2026-12-29", "2026-12-31", "2027-01-05"]
    assert len(made["sessions"]) == 8  # 12 hours, 1.5 hours each
    assert courses.session_length(made) == "1 h 30 min"
    assert courses.last_day(made) == date(2027, 1, 21)


def test_course_without_a_length_gets_four_weeks():
    made = courses.make_course_plan({**COURSE, "hours": None}, [0, 2], 1, TODAY)
    assert len(made["sessions"]) == 8
    assert courses.session_length(made) == "30 min"


def test_missed_session_moves_the_rest():
    made = courses.make_course_plan(COURSE, [1, 3], 3, TODAY)
    made["sessions"][0]["done"] = True
    assert not courses.move_missed(made, date(2026, 12, 31))
    assert courses.move_missed(made, date(2027, 1, 2))
    assert [one["date"] for one in made["sessions"][:3]] == [
        "2026-12-29", "2027-01-05", "2027-01-07"]
    assert not courses.move_missed(made, date(2027, 1, 2))


def test_missed_session_does_not_land_on_a_day_already_used():
    made = courses.make_course_plan(COURSE, [1], 3, TODAY)
    made["sessions"][1]["done"] = True
    made["sessions"][1]["date"] = "2027-01-05"
    courses.move_missed(made, date(2027, 1, 5))
    assert made["sessions"][0]["date"] == "2027-01-12"


def test_changing_days_keeps_progress():
    old = courses.make_course_plan(COURSE, [1, 3], 3, TODAY)
    for session in old["sessions"][:4]:
        session["done"] = True
    new = courses.make_course_plan(COURSE, [5], 3, date(2027, 1, 8))
    kept = courses.keep_progress(old, new)
    assert len([one for one in kept["sessions"] if one["done"]]) == 4
    assert len([one for one in kept["sessions"] if not one["done"]]) == 2  # 6 of 12 hours left


def test_long_sessions_are_spread_over_more_days():
    assert courses.is_too_long([1, 4], 12)
    assert not courses.is_too_long([1, 4], 4)
    days = courses.spread_days([1, 4], 12)
    assert {1, 4} <= set(days) and len(days) == 6
    assert courses.spread_days([1], 5) == [1, 4, 6]
    for hours in range(1, 13):
        assert not courses.is_too_long(courses.spread_days([3], hours), hours)


def test_suggest_likes_favorites_and_skips_planned():
    plan = storage.empty_plan()
    other = {**COURSE, "id": "d", "fields": ["Acting"]}
    assert courses.suggest([COURSE, other], plan)["id"] == "c"
    plan["favorites"] = ["Acting"]
    assert courses.suggest([COURSE, other], plan)["id"] == "d"
    plan["courses"] = {"c": {}, "d": {}}
    assert courses.suggest([COURSE, other], plan) is None


def test_tips_need_free_time_and_can_be_quiet():
    plan = storage.empty_plan()
    storage.paint_days(plan, date(2027, 1, 1), date(2027, 1, 2))
    assert courses.good_free_time(plan, TODAY) is None
    storage.paint_days(plan, date(2027, 1, 5), date(2027, 1, 9))
    assert courses.good_free_time(plan, TODAY)["start"] == "2027-01-05"
    assert not courses.is_quiet(plan, TODAY)
    courses.be_quiet(plan, TODAY)
    assert courses.is_quiet(plan, TODAY + timedelta(days=4))
    assert not courses.is_quiet(plan, TODAY + timedelta(days=5))


# ---------- accounts ----------

def test_form_says_what_is_wrong():
    def check(email="a@b.fi", password="12345678", old_enough=True, is_new=True):
        return account.check_form(email, password, old_enough, is_new)

    assert check() is None
    assert "email" in check(email="a@b")
    assert "8 characters" in check(password="1234567")
    assert "16" in check(old_enough=False)
    assert check(password="123", old_enough=False, is_new=False) is None


def test_signing_in_keeps_both_plans():
    server, phone = storage.empty_plan(), storage.empty_plan()
    storage.save_opportunity(server, ITEM)
    server["saved"]["a"]["steps"][0]["done"] = True
    storage.save_opportunity(phone, ITEM)
    storage.save_opportunity(phone, make_item(id="b"))
    storage.add_event(server, "Exam", TODAY)
    storage.add_event(phone, "Exam", TODAY)
    storage.add_event(phone, "Party", TODAY)
    phone["notify"] = True
    server = storage.from_account(storage.for_account(server), phone)
    plan = storage.merge(server, phone)
    assert sorted(plan["saved"]) == ["a", "b"]
    assert plan["saved"]["a"]["steps"][0]["done"]  # the account wins
    assert [event["title"] for event in plan["events"]] == ["Exam", "Party"]
    assert plan["notify"] is True and "notify" not in storage.for_account(plan)


def test_broken_session_means_signed_out(tmp_path):
    path = tmp_path / "session.json"
    for content in ("oops", "{}", "[]"):
        path.write_text(content)
        assert not account.Account(str(path)).is_signed_in()


# ---------- voices ----------

def test_both_always_have_something_to_say():
    assert sorted(voices.PSST) == list(range(1, 11))
    assert sorted(voices.PRESTO) == list(range(0, 11))
    plan = storage.empty_plan()
    storage.save_opportunity(plan, ITEM)
    assert voices.about_plan(plan) == voices.PSST[10]
    plan["teller"] = "Presto"
    assert voices.about_plan(plan) == voices.PRESTO[0]


# ---------- notifications ----------

def test_a_weekly_date_reminds_once_a_week():
    plan = storage.empty_plan()
    storage.add_event(plan, "Dance class", date(2026, 12, 29), "week")
    days = [message["day"] for message in notify.make_messages([], [], plan, TODAY)]
    assert days[:2] == [date(2026, 12, 29), date(2027, 1, 5)]


def test_deadline_comes_first_and_the_day_gets_one_message():
    plan = storage.empty_plan()
    storage.save_opportunity(plan, ITEM)
    storage.add_event(plan, "Exam", date(2027, 1, 12))
    messages = notify.make_messages([ITEM], [], plan, TODAY)
    days = [message["day"] for message in messages]
    assert len(days) == len(set(days))
    message = messages[days.index(date(2027, 1, 12))]
    assert message["title"] == "Psst! 3 days left"
    assert message["body"] == "Test\nPlus 1 more in Pssto."


def test_presto_talks_like_presto():
    plan = storage.empty_plan()
    plan["teller"] = "Presto"
    plan["courses"]["c"] = courses.make_course_plan(COURSE, [1], 2, TODAY)
    message = notify.make_messages([], [COURSE], plan, TODAY)[0]
    assert message["title"] == "You said Tuesday. It's Tuesday."
    assert message["body"] == "Course, 2 h"


def test_finished_things_stay_quiet():
    plan = storage.empty_plan()
    storage.save_opportunity(plan, ITEM)
    for step in plan["saved"]["a"]["steps"]:
        step["done"] = True
    [message] = notify.make_messages([ITEM], [], plan, TODAY)
    assert message["title"] == "Psst! Did you send it?"
    applications.set_status(plan["saved"]["a"], "no", TODAY)
    assert notify.make_messages([ITEM], [], plan, TODAY) == []


# ---------- after the deadline ----------

def test_after_the_deadline_we_ask_and_then_wait():
    plan = storage.empty_plan()
    storage.save_opportunity(plan, ITEM, TODAY)
    saved = plan["saved"]["a"]
    deadline = planner.get_deadline(ITEM, saved)
    next_day = deadline + timedelta(days=1)
    assert applications.questions(plan, [ITEM], deadline) == []
    assert applications.questions(plan, [ITEM], next_day) == [(ITEM, saved)]
    applications.ask_later(saved, next_day)
    assert applications.questions(plan, [ITEM], next_day) == []
    applications.set_status(saved, "sent", next_day)
    assert applications.questions(plan, [ITEM], next_day + timedelta(days=13)) == []
    assert applications.questions(plan, [ITEM], next_day + timedelta(days=14)) != []
    interview = next_day + timedelta(days=30)
    applications.add_date(plan, ITEM, saved, "Interview", interview)
    applications.plan_question(saved, next_day)
    assert [stage["name"] for stage in saved["stages"]] == ["Interview"]
    assert applications.question_day(ITEM, saved) == interview + timedelta(days=1)
    applications.set_status(saved, "got", interview)
    assert applications.question_day(ITEM, saved) is None


def test_sent_ones_leave_the_calendar_and_the_score():
    plan = storage.empty_plan()
    storage.save_opportunity(plan, ITEM, TODAY)
    storage.tick(plan["saved"]["a"]["steps"][0], TODAY)
    applications.set_status(plan["saved"]["a"], "sent", TODAY)
    entries = planner.calendar_entries([ITEM], [], plan, TODAY)
    assert [entry["done"] for entry in entries] == [True]
    assert planner.count_done(plan) == (1, 1)


def test_untouched_ones_can_go_without_asking():
    plan = storage.empty_plan()
    storage.save_opportunity(plan, ITEM, TODAY)
    assert storage.is_untouched(plan["saved"]["a"], ITEM)
    storage.tick(plan["saved"]["a"]["steps"][0], TODAY)
    assert not storage.is_untouched(plan["saved"]["a"], ITEM)


def test_old_saved_openings_get_the_new_parts():
    plan = {"saved": {"a": {"steps": planner.make_steps(ITEM), "deadline": None}}, "events": []}
    saved = storage.update_old_plan(plan, [ITEM])["saved"]["a"]
    assert saved["status"] == "preparing" and saved["sent_on"] is None


# ---------- can I apply? ----------

def test_can_i_apply():
    plan = storage.empty_plan()
    item = make_item(ages=[16, 19], where=["Finland"], language="Finnish (or Swedish)",
                     passport={"citizens": ["FI"]}, degrees=["Bachelor"])
    assert not fit.knows_me(plan)
    assert fit.answer(fit.check(item, plan)) == fit.CHECK
    plan["age"], plan["filters"]["passport"] = 18, "FI"
    plan["about_me"] = {"study": "Finished high school", "home": "Finland",
                        "languages": ["Swedish"], "levels": {}}
    assert fit.answer(fit.check(item, plan)) == fit.YES
    plan["age"] = 25
    assert fit.answer(fit.check(item, plan)) == fit.NO
    plan["age"], plan["about_me"]["languages"] = 18, ["English"]
    assert fit.answer(fit.check(item, plan)) == fit.NO


def test_not_knowing_is_never_a_no():
    empty = make_item(ages=None, where=[], degrees=[])
    for study in fit.STUDIES:
        plan = storage.empty_plan()
        plan["age"], plan["filters"]["passport"] = 12, "IR"
        plan["about_me"] = {"study": study, "home": "Iran", "languages": ["Persian"],
                            "levels": {}}
        assert fit.answer(fit.check(empty, plan)) == fit.CHECK


def test_what_you_tell_us_stays_on_the_phone():
    plan = storage.empty_plan()
    plan["age"], plan["about_me"]["home"] = 17, "Iran"
    sent = storage.for_account(plan)
    assert "age" not in sent and "about_me" not in sent
    assert storage.from_account({**sent, "age": 40}, plan)["age"] == 17


# ---------- free days, Wrapped and old checks ----------

def test_free_days_before_the_deadline():
    plan = storage.empty_plan()
    end = TODAY + timedelta(days=10)
    assert planner.free_days_text(end, plan["free"], TODAY) is None
    storage.paint_days(plan, TODAY - timedelta(days=3), TODAY + timedelta(days=1), "free")
    storage.paint_days(plan, end, end + timedelta(days=5), "maybe")
    assert planner.free_days_before(end, plan["free"], TODAY) == (2, 1)
    assert planner.free_days_text(end, plan["free"], TODAY) == (
        "You have 2 free days before it closes, and 1 you can make free.")


def test_wrapped_never_shows_a_no():
    plan = storage.empty_plan()
    day = date(2027, 1, 20)
    storage.save_opportunity(plan, ITEM, day)
    saved = plan["saved"]["a"]
    storage.tick(saved["steps"][0], day)
    applications.set_status(saved, "sent", day)
    applications.set_status(saved, "no", day)
    numbers = wrapped.count_month(plan, [ITEM], 2027, 1)
    assert (numbers["found"], numbers["steps"], numbers["sent"], numbers["got"]) == (1, 1, 1, 0)
    assert "no" not in " ".join(words for _, words in wrapped.lines(numbers)).split()
    assert wrapped.is_time(plan, [ITEM], date(2027, 2, 2))
    assert not wrapped.is_time(plan, [ITEM], date(2027, 2, 20))
    plan["wrapped_seen"] = "2027-01"
    assert not wrapped.is_time(plan, [ITEM], date(2027, 2, 2))


def test_old_checks_get_a_warning():
    item = make_item(checked="2026-12-29")
    assert not planner.is_old_check(item, date(2027, 2, 27))
    assert planner.is_old_check(item, date(2027, 2, 28))


# ---------- What's next? ----------

def next_item(**changes):
    return make_item(**{"type": "Competitions", "checked": "2026-12-30", **changes})


def test_picks_are_possible_and_have_reasons():
    plan = storage.empty_plan()
    good = next_item(id="good", ages=[15, 20], deadline="2027-02-20", flags=["Free"])
    items = [good, next_item(id="old", ages=[30, None], deadline="2027-02-20"),
             next_item(id="rush", deadline=(TODAY + timedelta(days=1)).isoformat()),
             next_item(id="other", fields=["Music"], deadline="2027-02-20"),
             next_item(id="stop", deadline="2027-02-20", notes=[{"level": "stop", "text": "No"}])]
    assert picks.choose(items, plan, TODAY) == []  # we don't know what they like yet
    plan["favorites"], plan["age"] = ["Creative Writing"], 17
    assert picks.choose(items, plan, TODAY) == [good]
    words = picks.reasons(good, plan, TODAY)
    assert "You like Creative Writing" in words and "Free to join" in words
    picks.hide(plan, good)
    assert picks.choose(items, plan, TODAY) == []


def test_picks_change_and_are_not_all_the_same_kind():
    plan = storage.empty_plan()
    plan["favorites"] = ["Creative Writing"]
    items = [next_item(id=str(number), deadline="2027-03-01") for number in range(4)]
    first = picks.choose(items, plan, TODAY)
    assert len(first) == picks.MOST_OF_A_KIND
    picks.show_others(plan, first)
    second = picks.choose(items, plan, TODAY)
    assert not {one["id"] for one in first} & {one["id"] for one in second}
    picks.show_others(plan, second)
    picks.show_others(plan, picks.choose(items, plan, TODAY))  # starts again
    assert len(plan["picks"]["seen"]) == 2


# ---------- the week ----------

def test_weekly_message_only_on_sunday_and_only_when_asked():
    sunday = date(2027, 1, 3)
    items = [next_item(id=str(number), deadline="2027-01-06") for number in range(3)]
    plan = storage.empty_plan()
    for item in items:
        storage.save_opportunity(plan, item)
    assert planner.deadlines_in_week(items, plan, sunday) == 3
    assert notify.weekly_message(sunday, items, plan) is None
    plan["weekly"] = True
    title, body = notify.weekly_message(sunday, items, plan)
    assert title == "Psst! Busy week" and body.startswith("3 deadlines")
    assert notify.weekly_message(sunday + timedelta(days=1), items, plan) is None
    assert notify.weekly_message(sunday, [], storage.empty_plan() | {"weekly": True}) is None
    days = [one["day"] for one in notify.make_messages(items, [], plan, sunday)]
    assert len(days) == len(set(days))  # still one message a day at most
    message = notify.make_message(sunday, [("Tomorrow!", "Test")], (title, body))
    assert message["title"] == "Tomorrow!" and "Your week: 3 deadlines" in message["body"]
    assert notify.weekly_message(date(2027, 1, 10), items, plan) is None  # those are over


def test_language_level():
    item = make_item(language="German B1-B2")

    def ask(level):
        return fit.check_language(item, ["German"], {"German": level})[0]

    assert [ask(level) for level in ("A2", "B1", "B2", fit.OWN_LANGUAGE, None)] == [
        fit.NO, fit.CHECK, fit.YES, fit.YES, fit.CHECK]
    assert fit.check_language(item, ["English"], {})[0] == fit.NO
    often = make_item(language="Finnish, often B1")
    assert fit.check_language(often, ["Finnish"], {"Finnish": "A2"})[0] == fit.CHECK


def test_course_data_is_complete():
    fields = planner.FIELDS
    items = planner.load_opportunities("data/courses.json")
    assert len({item["id"] for item in items}) == len(items)
    for item in items:
        assert item["link"].startswith("https://")
        assert set(item["fields"]) <= set(fields)
        assert item["certificate"] in courses.CERTIFICATES
        planner.to_date(item["checked"])
        planner.to_date(item["finish_by"])


# ---------- the route after Sent ----------

def sent_plan(*names):
    """A plan with ITEM, sent today, and these stages on its route."""
    plan = storage.empty_plan()
    storage.save_opportunity(plan, ITEM, TODAY)
    saved = plan["saved"]["a"]
    applications.set_status(saved, "sent", TODAY)
    for name in names:
        assert route.add_kind(plan, ITEM, saved, name)
    return plan, saved


def names_of(saved):
    return [stage["name"] for stage in saved["stages"]]


def test_the_four_statuses_stay():
    assert list(applications.STATUSES) == ["preparing", "sent", "got", "no"]


def test_stages_get_a_good_order_and_no_doubles():
    _, saved = sent_plan("Answer", "Interview", "Language score")
    assert names_of(saved) == ["Language score", "Interview", "Answer"]
    assert not route.add(saved, route.new_stage("  "))
    assert not route.add(saved, route.new_stage("interview"))
    assert route.add(saved, route.new_stage("My video", route.YOU))
    assert names_of(saved) == ["Language score", "My video", "Interview", "Answer"]


def test_a_route_has_eight_stops_at_most():
    _, saved = sent_plan("Answer")
    added = [route.add(saved, route.new_stage(f"Stage {number}")) for number in range(9)]
    assert added.count(True) == 6
    assert len(route.stops(saved)) == route.MOST_STOPS


def test_a_checklist_step_moves_and_comes_back():
    _, saved = sent_plan("Answer")
    step = next(one for one in saved["steps"] if one["text"] == "Fixed")
    assert route.move_step(saved, step)
    assert names_of(saved) == ["Fixed", "Answer"]
    assert saved["stages"][0]["date"] == "2027-02-15"
    assert saved["stages"][0]["turn"] == route.YOU
    assert step not in saved["steps"]
    route.remove(saved, saved["stages"][0])
    assert step in saved["steps"] and names_of(saved) == ["Answer"]


def test_sending_is_not_left_after_sending():
    _, saved = sent_plan()
    saved["steps"].append(storage.own_step("Send it"))
    assert "Send it" not in [step["text"] for step in route.steps_left(saved)]
    assert len(route.steps_left(saved)) == 3


def test_only_a_tick_moves_the_route():
    _, saved = sent_plan("Language score", "Interview", "Answer")
    route.set_date(saved["stages"][0], TODAY + timedelta(days=2))
    assert route.progress_text(saved) == "1 of 4 done"
    assert "it was on" in route.plan_line(saved, TODAY + timedelta(days=90))
    assert route.progress_text(saved) == "1 of 4 done"  # time went by, nothing moved
    route.tick(saved, saved["stages"][1], TODAY)  # the interview came first
    assert names_of(saved) == ["Interview", "Language score", "Answer"]
    assert [stop["state"] for stop in route.stops(saved)] == ["Done", "Done", "Next", "Later"]
    route.tick(saved, saved["stages"][0], TODAY)
    assert route.progress_text(saved) == "1 of 4 done"
    assert "done_on" not in saved["stages"][0]


def test_stages_change_places_but_not_the_done_ones():
    _, saved = sent_plan("Language score", "Documents", "Answer")
    route.move(saved, saved["stages"][1], -1)
    assert names_of(saved) == ["Documents", "Language score", "Answer"]
    route.tick(saved, saved["stages"][0], TODAY)
    assert not route.can_move(saved, saved["stages"][0], 1)
    assert not route.can_move(saved, saved["stages"][1], -1)
    assert not route.can_move(saved, saved["stages"][2], 1)


def test_the_line_in_my_plan():
    _, saved = sent_plan()
    assert route.plan_line(saved, TODAY) == "Sent. What's still left?"
    _, saved = sent_plan("Language score")
    assert route.plan_line(saved, TODAY) == "Sent. Next: Language score, no date yet"
    route.set_date(saved["stages"][0], TODAY + timedelta(days=3))
    assert route.plan_line(saved, TODAY) == "Sent. Next: Language score, 3 days left"
    route.tick(saved, saved["stages"][0], TODAY)
    assert route.plan_line(saved, TODAY) == "Sent. All done. Now we wait."


def test_we_remind_on_your_turn_and_only_ask_on_theirs():
    plan, saved = sent_plan("Language score", "Answer")
    day = TODAY + timedelta(days=10)
    for stage in saved["stages"]:
        route.set_date(stage, day)
    applications.plan_question(saved, TODAY)

    def bodies(when):
        return [body for _, body in notify.reminders_for(when, [ITEM], [], plan, TODAY)]

    for days in route.REMIND_DAYS:
        assert bodies(day - timedelta(days=days)) == ["Language score (Test)"]
    assert bodies(day - timedelta(days=5)) == []
    route.tick(saved, saved["stages"][0], TODAY)
    applications.plan_question(saved, TODAY)
    assert bodies(day) == []
    title, body = notify.reminders_for(day + timedelta(days=1), [ITEM], [], plan, TODAY)[0]
    assert "Any news?" in title and body == "Answer (Test)"


def test_an_interview_with_a_date_becomes_your_turn():
    plan, saved = sent_plan("Interview")
    assert saved["stages"][0]["turn"] == route.THEM
    applications.add_date(plan, ITEM, saved, "Interview", TODAY + timedelta(days=5))
    assert saved["stages"][0]["turn"] == route.YOU
    saved["stages"][0]["turn"] = route.THEM  # the user knows better
    route.set_date(saved["stages"][0], TODAY + timedelta(days=6))
    assert saved["stages"][0]["turn"] == route.THEM


def test_stage_dates_are_on_the_calendar():
    plan, saved = sent_plan("Language score", "Answer")
    route.set_date(saved["stages"][0], TODAY + timedelta(days=4))

    def texts():
        return [entry["text"] for entry in planner.calendar_entries([ITEM], [], plan, TODAY)
                if not entry["done"]]

    assert texts() == ["Language score: Test"]
    applications.set_status(saved, "no", TODAY)
    assert texts() == []


def test_after_three_not_yet_we_ask_every_two_weeks():
    _, saved = sent_plan("Answer")
    waits = []
    for _ in range(5):
        applications.ask_later(saved, TODAY)
        waits.append((applications.question_day(ITEM, saved) - TODAY).days)
    assert waits == [3, 3, 14, 14, 14]
    applications.plan_question(saved, TODAY)  # there is news
    applications.ask_later(saved, TODAY)
    assert (applications.question_day(ITEM, saved) - TODAY).days == 3


def test_no_deadline_asks_after_thirty_days():
    plan, item = storage.empty_plan(), make_item(deadline=None)
    storage.save_opportunity(plan, item, TODAY)
    saved = plan["saved"]["a"]
    assert applications.question_day(item, saved) == TODAY + timedelta(days=30)
    opens = make_item(deadline=None, opens="2027-03-01")
    assert applications.question_day(opens, saved) == date(2027, 3, 31)
    assert applications.question_day(make_item(deadline=None, type="Handy links"), saved) is None
    assert applications.question_day(make_item(deadline=None, closed=True), saved) is None
    saved["saved_on"] = None  # from an old version
    assert applications.question_day(item, saved) is None


def test_got_it_can_have_a_last_day_to_say_yes():
    plan, saved = sent_plan("Answer")
    applications.set_status(saved, "got", TODAY)
    saved["accept_by"] = (TODAY + timedelta(days=5)).isoformat()
    entries = planner.calendar_entries([ITEM], [], plan, TODAY)
    assert "Accept it: Test" in [entry["text"] for entry in entries]
    tomorrow = TODAY + timedelta(days=4)
    assert notify.reminders_for(tomorrow, [ITEM], [], plan, TODAY)[0][1] == "Accept it: Test"
    saved["accepted"] = True
    assert notify.reminders_for(tomorrow, [ITEM], [], plan, TODAY) == []
    applications.set_status(saved, "sent", TODAY)
    assert saved["accept_by"] is None


def test_after_a_no_we_show_three_open_ones():
    plan, _ = sent_plan()
    items = [ITEM, make_item(id="job", type="Jobs"), make_item(id="over", deadline="2026-01-01"),
             make_item(id="far", fields=["Music"]), make_item(id="b"), make_item(id="c"),
             make_item(id="d"), make_item(id="bad", notes=[{"level": "stop", "text": "No"}])]
    found = [one["id"] for one in applications.still_open(items, ITEM, plan, TODAY)]
    assert found == ["b", "c", "d"]
    few = [one["id"] for one in applications.still_open(items[:5], ITEM, plan, TODAY)]
    assert few == ["b", "job"]


def test_a_sent_one_from_an_old_version_gets_a_route(tmp_path):
    old = {"steps": planner.make_steps(ITEM), "deadline": None, "status": "sent",
           "ask_on": "2027-01-21", "saved_on": "2026-12-01", "sent_on": "2026-12-20",
           "got_on": None}
    event = {"title": "Interview: Test", "date": "2027-01-20", "repeat": None}
    path = tmp_path / "plan.json"
    path.write_text(json.dumps({"saved": {"a": old}, "events": [event]}))
    plan = storage.load_plan(str(path), [ITEM])
    saved = plan["saved"]["a"]
    assert saved["stages"] == [] and saved["not_yet"] == 0 and saved["ask_on"] == "2027-01-21"
    assert route.plan_line(saved, TODAY) == "Sent. What's still left?"
    # The old date moves to the route, so it is not on the calendar twice.
    assert route.add_kind(plan, ITEM, saved, "Interview")
    assert saved["stages"][0]["date"] == "2027-01-20" and plan["events"] == []
    storage.save_plan(str(path), plan)
    assert storage.load_plan(str(path), [ITEM]) == plan


def test_wrapped_counts_ticked_stages():
    plan, saved = sent_plan("Documents")
    route.tick(saved, saved["stages"][0], TODAY)
    assert wrapped.count_month(plan, [ITEM], 2026, 12)["steps"] == 1


# ---------- Google, the email and the guide ----------

def test_google_link_and_code():
    secret, mark = signin.make_secret()
    assert secret != mark and "=" not in mark and 43 <= len(secret) <= 128
    link = signin.google_link("com.heypssto.pssto.auth://oauth_callback", mark)
    assert link.startswith("https://") and secret not in link and mark in link
    assert "provider=google" in link and "auth%3A%2F%2Foauth_callback" in link
    assert signin.read_code("com.heypssto.pssto.auth://oauth_callback?code=abc") == "abc"
    assert signin.read_code("http://127.0.0.1:8127/oauth_callback?error=access_denied") is None


def test_the_email_is_remembered_only_when_wanted(tmp_path):
    path = str(tmp_path / "session.json")
    person = account.Account(path)
    assert person.last_email() == ""
    person.keep_email(" ange@example.com ")
    person.forget()  # signing out does not forget the email
    assert account.Account(path).last_email() == "ange@example.com"
    person.keep_email(None)
    assert person.last_email() == ""
    person.keep_email(None)  # nothing to forget is fine


def test_forgot_password_forms():
    assert account.check_code(" 123 456 ") is None and account.clean_code(" 123 456 ") == "123456"
    assert "numbers" in account.check_code("12345") and "numbers" in account.check_code("abcdef")
    assert "email" in account.check_email("a@b") and account.check_email(" a@b.fi ") is None
    assert "8 characters" in account.check_new_password("1234567")


def test_a_code_gives_a_new_password(tmp_path, monkeypatch):
    person = account.Account(str(tmp_path / "session.json"))
    asked = []

    async def send(method, path, body=None, token=None, headers=None):
        asked.append((method, path, body, token))
        return {"access_token": "key", "refresh_token": "next", "expires_in": 3600,
                "user": {"email": "a@b.fi", "id": "1"}} if path.endswith("verify") else {}

    async def forgot():
        await person.send_code("a@b.fi")
        answer = await person.use_code("a@b.fi", "123 456")
        assert not person.is_signed_in()  # not before the new password is saved
        await person.set_password(answer, "a new password")

    monkeypatch.setattr(person, "send", send)
    asyncio.run(forgot())
    assert [path.split("/")[-1] for _, path, _, _ in asked] == ["recover", "verify", "user"]
    assert asked[1][2] == {"type": "recovery", "email": "a@b.fi", "token": "123456"}
    assert asked[2] == ("PUT", "/auth/v1/user", {"password": "a new password"}, "key")
    assert person.is_signed_in()


def test_a_new_account_opens_with_a_code(tmp_path, monkeypatch):
    person = account.Account(str(tmp_path / "session.json"))
    answers, asked = [], []

    async def send(method, path, body=None, token=None, headers=None):
        asked.append((path.split("/")[-1], body))
        answer = answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def problem(code):
        error = account.AccountError(account.PROBLEMS[code])
        error.code = code
        return error

    monkeypatch.setattr(person, "send", send)
    answers.append({"id": "1", "identities": [{}]})
    with pytest.raises(account.NeedsCode):
        asyncio.run(person.sign_up("a@b.fi", "a password"))
    answers.append({"id": "1", "identities": []})  # somebody else has this email
    with pytest.raises(account.AccountError, match="already has an account"):
        asyncio.run(person.sign_up("a@b.fi", "a password"))
    answers.append(problem("email_not_confirmed"))
    with pytest.raises(account.NeedsCode):
        asyncio.run(person.sign_in("a@b.fi", "a password"))
    answers.append(problem("otp_expired"))
    with pytest.raises(account.AccountError, match="wrong or too old"):
        asyncio.run(person.confirm("a@b.fi", "111111", "a password"))
    assert not person.is_signed_in()
    answers += [{"access_token": "key", "refresh_token": "next", "expires_in": 3600,
                 "user": {"email": "a@b.fi", "id": "1"}}, problem("same_password")]
    asyncio.run(person.confirm("a@b.fi", "123 456", "a password"))
    assert person.is_signed_in()
    assert asked[-2] == ("verify", {"type": "email", "email": "a@b.fi", "token": "123456"})


def test_the_guide_is_complete():
    places = {"discover", "calendar", "plan", "me", "filters", "about you", "learn", "settings",
              "free time", "life admin", "safety", "contact", "account"}
    questions = [one for group in guide.QUESTIONS.values() for one in group]
    assert len({question for question, _, _ in questions}) == len(questions)
    for _, steps, button in questions:
        assert len(steps) > 0 and all(step.strip() for step in steps)
        assert button is None or button[1] in places
    assert guide.count_words(2906) == "2,900"
    assert "2,900" in guide.PSST_HELLO["text"].format(count=guide.count_words(2906))


def test_a_tip_goes_away_for_good(tmp_path):
    plan = storage.empty_plan()
    storage.hide_tip(plan, "calendar")
    storage.hide_tip(plan, "calendar")
    assert plan["tips"] == ["calendar"]
    del plan["tips"]  # a plan from an older version
    path = str(tmp_path / "plan.json")
    storage.save_plan(path, plan)
    assert storage.load_plan(path, [ITEM])["tips"] == []
