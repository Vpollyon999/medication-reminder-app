"""Unit tests for the deterministic frontend code. Run with one command: pytest"""
from datetime import datetime, timezone

from frontend.i18n import KEYS, LANGS, has_key, t
from frontend.logic import (
    MAX_WORDS, alert_state, demo_routine, describe_when, event_line, format_time, is_done_today,
    local_day, make_step_id, minutes_until, patient_phase, remove_step, time_from_now,
    validate_contact_form, validate_task_form, word_count,
)

TZ = "UTC"  # fixed zone, so expected values never depend on the machine
NOON = int(datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc).timestamp() * 1000)


def step(**over):
    return {"id": "m1", "kind": "medication", "type": "tablet", "title": "Morning tablet", "time": "08:00",
            "afterStepId": None, "waitMinutes": None, **over}


def form(**over):
    return {"title": "Evening tablet", "kind": "medication", "type": "tablet", "dosage": "", "instruction": "",
            "purpose": "", "when": "time", "time": "20:00", **over}


def test_time_helpers_use_the_given_time_zone():
    assert format_time(NOON, TZ) == "12:00"
    assert format_time(NOON + 5 * 60_000 - 12 * 3600_000, TZ) == "00:05"  # never 24:05
    assert format_time(NOON, "Asia/Seoul") == "21:00"
    assert local_day(NOON + 11.5 * 3600_000, "Asia/Seoul") == "2026-12-04"
    assert time_from_now(NOON, 2, TZ) == "12:02"
    assert len(format_time(NOON, "Africa/Casablanca")) == 5


def test_minutes_until_counts_forward_only():
    assert minutes_until("08:30", "08:00") == 30
    assert minutes_until("08:00", "08:00") == 0
    assert minutes_until("08:00", "08:01") is None
    assert minutes_until(None, "08:00") is None
    assert minutes_until("8:00", "07:00") is None


def test_word_count_matches_the_backend_rule():
    assert word_count("Morning tablet", "tablet", "", "Take it", "") == 5
    assert word_count("", "") == 0


def test_make_step_id_is_safe_and_unique():
    assert make_step_id("Évening Tablet!") == "evening-tablet"
    assert make_step_id("Evening tablet", ["evening-tablet"]) == "evening-tablet-2"
    assert make_step_id("!!!") == "task"
    assert len(make_step_id("x" * 80)) == 30


def test_valid_medication_at_a_set_time_becomes_a_step():
    r = validate_task_form(form())
    assert r["ok"] is True
    assert r["step"] == {
        "id": "evening-tablet", "kind": "medication", "title": "Evening tablet", "type": "tablet", "dosage": "",
        "instruction": "", "purpose": "", "time": "20:00", "afterStepId": None, "waitMinutes": None,
    }


def test_task_form_rejects_what_the_backend_would_reject():
    assert validate_task_form(form(title="  "))["ok"] is False
    assert validate_task_form(form(title="x" * 31))["ok"] is False
    assert validate_task_form(form(type=""))["ok"] is False  # a medication needs a type
    assert validate_task_form(form(time="25:00"))["ok"] is False
    assert validate_task_form(form(kind="pill"))["ok"] is False
    long = validate_task_form(form(instruction="one two three four five six seven eight nine ten eleven twelve thirteen"))
    assert long["ok"] is False
    assert long["words"] > MAX_WORDS
    assert "words" in " ".join(long["errors"])


def test_item_needs_no_type_and_may_follow_at_once():
    r = validate_task_form(form(kind="item", title="Wallet", type="", when="after", afterStepId="m1", waitMinutes="0"), [step()])
    assert r["ok"] is True
    assert r["step"]["type"] is None
    assert r["step"]["waitMinutes"] == 0
    assert r["step"]["time"] is None


def test_follow_on_medication_must_name_an_earlier_step_and_wait_1_to_600():
    base = form(when="after", afterStepId="m1", waitMinutes="30")
    assert validate_task_form(base, [step()])["ok"] is True
    assert validate_task_form(base, [])["ok"] is False  # no such step
    assert validate_task_form({**base, "waitMinutes": "0"}, [step()])["ok"] is False
    assert validate_task_form({**base, "waitMinutes": "601"}, [step()])["ok"] is False
    assert validate_task_form({**base, "waitMinutes": "1.5"}, [step()])["ok"] is False
    assert validate_task_form({**base, "waitMinutes": ""}, [step()])["ok"] is False
    assert validate_task_form({**base, "waitMinutes": 30}, [step()])["ok"] is True


def test_contact_form_checks_name_phone_and_limit():
    ok = validate_contact_form({"name": " Karim ", "phone": "+212 6-12.34.56.78"})
    assert ok["contact"] == {"name": "Karim", "phone": "+212612345678"}
    assert validate_contact_form({"name": "Karim", "phone": "0612345678"})["ok"] is False
    assert validate_contact_form({"name": "", "phone": "+212612345678"})["ok"] is False
    assert validate_contact_form({"name": "A", "phone": "+212612345678"}, [{}, {}, {}], 3)["ok"] is False


def test_remove_step_protects_dependent_tasks_and_the_last_task():
    a = step()
    b = step(id="m2", afterStepId="m1", waitMinutes=30, time=None)
    assert remove_step([a, b], "m1")["ok"] is False
    assert remove_step([a], "m1")["ok"] is False
    assert remove_step([a, b], "m2")["steps"] == [a]


def test_describe_when_explains_the_schedule():
    a = step()
    b = step(id="m2", title="Skin cream", afterStepId="m1", waitMinutes=30, time=None)
    assert describe_when(a, [a, b]) == "08:00"
    assert describe_when(b, [a, b]) == "30 min after Morning tablet"


def test_demo_routine_passes_the_same_rules_as_the_backend():
    first, second = demo_routine(NOON, TZ)
    assert first["time"] == "12:02"
    assert second["afterStepId"] == first["id"]
    for s in (first, second):
        assert word_count(s["title"], s["type"], s["dosage"], s["instruction"], s["purpose"]) <= MAX_WORDS, s["id"]


def run(**over):
    return {"runKey": "2026-12-03|m1", "status": "upcoming", "title": "Morning tablet", "dueTime": "08:00", **over}


def test_patient_phase_picks_the_right_screen():
    assert patient_phase({"screen": "home", "current": None, "today": []})["phase"] == "empty"
    r = run(status="reminding")
    assert patient_phase({"screen": "reminder", "current": r, "today": [r]})["phase"] == "reminder"
    assert patient_phase({"screen": "follow_up", "current": run(), "today": [run()]})["phase"] == "follow_up"
    assert patient_phase({"screen": "help", "current": run(), "today": [run()]})["phase"] == "help"
    assert patient_phase({"screen": "home", "current": None, "today": [run(status="done")]})["phase"] == "all_done"
    waiting = patient_phase({"screen": "home", "current": None, "today": [run(status="done"), run(runKey="k2", dueTime="08:30")]})
    assert waiting["phase"] == "waiting"
    assert waiting["next"]["runKey"] == "k2"
    assert waiting["started"] is True
    assert patient_phase({"screen": "home", "current": None, "today": [run()]})["started"] is False
    assert patient_phase(None)["phase"] == "empty"


def test_alert_state_tells_the_caregiver_where_an_alert_stands():
    assert alert_state({"stepStatus": "done", "acknowledgedAt": 1}) == "answered"
    assert alert_state({"stepStatus": "escalated", "acknowledgedAt": 1}) == "acknowledged"
    assert alert_state({"stepStatus": "escalated", "calledAt": 1}) == "calling"
    assert alert_state({"stepStatus": "escalated"}) == "open"


def test_is_done_today_only_counts_todays_done_events_for_that_step():
    events = [{"type": "done", "runKey": "2026-12-03|m1", "at": NOON}, {"type": "help", "runKey": "2026-12-03|m2", "at": NOON}]
    assert is_done_today(events, "m1", NOON + 60_000, TZ) is True
    assert is_done_today(events, "m2", NOON, TZ) is False
    assert is_done_today(events, "m1", NOON + 24 * 3600_000, TZ) is False
    assert is_done_today(events, "other-m1", NOON, TZ) is False


def test_event_line_writes_plain_history_lines_and_skips_noise():
    title_of = lambda _key: "Morning tablet"  # noqa: E731
    assert event_line({"type": "done", "runKey": "x|m1", "at": NOON}, title_of, TZ) == "12:00 Morning tablet: done"
    assert event_line({"type": "acknowledged", "at": NOON}, title_of, TZ) == "12:00 alert acknowledged"
    assert event_line({"type": "follow_up", "runKey": "x|m1", "at": NOON}, title_of, TZ) is None


def test_every_patient_sentence_exists_in_all_three_languages():
    for lang in LANGS:
        assert [k for k in KEYS if not has_key(lang, k)] == [], lang
    assert t("fr", "done") == "Fait"
    assert t("en", "all", name="Nora") == "All done. Have a good day, Nora."
    assert t("en", "unknown-key") == "unknown-key"
    assert LANGS["ar"]["dir"] == "rtl"
