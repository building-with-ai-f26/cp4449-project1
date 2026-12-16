"""Route tests for every API the app calls, with a fake AI (no network, no credits).

Each test fakes OpenRouter's HTTP reply, so the real request -> prompt -> parse -> clean-up path runs.
Run: .venv/bin/python -m unittest discover tests
"""

import json
import os
import unittest
from unittest import mock

import requests

import app as app_module


def ai_reply(content, status=200):
    """A fake OpenRouter HTTP response whose message text is `content` (a dict is sent as JSON)."""
    res = mock.Mock(status_code=status)
    text = content if isinstance(content, str) else json.dumps(content)
    res.json.return_value = {"choices": [{"message": {"content": text}}], "usage": {}}
    if status >= 400:
        res.raise_for_status.side_effect = requests.HTTPError(response=res)
    else:
        res.raise_for_status.return_value = None
    return res


class FakeAITest(unittest.TestCase):
    """Base: a test client, a fresh rate limit, a fake API key, and a fake OpenRouter."""

    def setUp(self):
        app_module.limiter.reset()
        self.client = app_module.app.test_client()
        env = mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": "test-key"})
        env.start()
        self.addCleanup(env.stop)
        self.replies = []
        post = mock.patch.object(app_module.requests, "post", side_effect=self._next_reply)
        self.ai = post.start()
        self.addCleanup(post.stop)
        # Keep the "[ai] ..." server logs out of the test output.
        quiet = mock.patch("builtins.print")
        quiet.start()
        self.addCleanup(quiet.stop)

    def _next_reply(self, *args, **kwargs):
        return self.replies.pop(0)

    def reply_with(self, *contents):
        self.replies = [c if isinstance(c, mock.Mock) else ai_reply(c) for c in contents]

    def prompt(self, call=0):
        """The user prompt sent to the AI on the given call."""
        return self.ai.call_args_list[call].kwargs["json"]["messages"][1]["content"]


# ---------- /api/options ----------

class OptionsRouteTest(FakeAITest):
    TRIP = {"origin": "New York", "ideas": {"where": "somewhere warm"}, "decided": {"when": "April 10-18"}}

    def test_normal_reply_is_returned(self):
        self.reply_with({"note": "", "options": [{"name": "Guatemala", "why_it_fits": ["warm"]}]})
        res = self.client.post("/api/options", json={"trip": self.TRIP, "decide": "where"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["options"][0]["name"], "Guatemala")
        self.assertEqual(self.ai.call_count, 1)

    def test_prompt_has_the_trip_and_the_decision(self):
        self.reply_with({"note": "", "options": []})
        self.client.post("/api/options", json={"trip": self.TRIP, "decide": "where"})
        text = self.prompt()
        self.assertIn("They want to decide: Where (destination)", text)
        self.assertIn("- Leaving from: New York", text)
        self.assertIn("(not decided yet): somewhere warm", text)
        self.assertIn("April 10-18", text)

    def test_every_prompt_starts_with_todays_date(self):
        self.reply_with({"options": []})
        self.client.post("/api/options", json={"trip": {}, "decide": "where"})
        self.assertTrue(self.prompt().startswith("Today's date: "))

    def test_total_is_recomputed_from_the_breakdown(self):
        option = {"name": "A", "estimated_cost": "~$500", "cost_breakdown": ["Flights ~$500", "Lodging ~$300-400"]}
        self.reply_with({"options": [option]})
        res = self.client.post("/api/options", json={"trip": {}, "decide": "where"})
        self.assertEqual(res.get_json()["options"][0]["estimated_cost"], "~$800-900")

    def test_no_options_and_a_note_pass_through(self):
        self.reply_with({"note": "This budget can't cover flights.", "options": []})
        data = self.client.post("/api/options", json={"trip": {}, "decide": "transport"}).get_json()
        self.assertEqual(data, {"note": "This budget can't cover flights.", "options": []})

    def test_not_quite_right_feedback_reaches_the_prompt(self):
        # What the calendar's "Not quite right?" box sends for a topic that isn't decided yet.
        trip = {"ideas": {"where": "Guatemala"},
                "rejected": {"where": {"options": ["Costa Rica", "Belize"], "feedback": ["too touristy"]}}}
        self.reply_with({"options": []})
        self.client.post("/api/options", json={"trip": trip, "decide": "where"})
        text = self.prompt()
        self.assertIn("Already ruled out for Where (destination): Costa Rica; Belize", text)
        self.assertIn("didn't like about earlier Where (destination) options: too touristy", text)

    def test_ruled_out_options_are_dropped_once_decided(self):
        trip = {"decided": {"where": "Guatemala"}, "rejected": {"where": {"options": ["Belize"], "feedback": ["meh"]}}}
        self.reply_with({"options": []})
        self.client.post("/api/options", json={"trip": trip, "decide": "stay"})
        self.assertNotIn("Belize", self.prompt())

    def test_reply_in_code_fences_is_parsed(self):
        self.reply_with('```json\n{"options": [{"name": "Fenced"}]}\n```')
        res = self.client.post("/api/options", json={"trip": {}, "decide": "where"})
        self.assertEqual(res.get_json()["options"][0]["name"], "Fenced")

    def test_reply_with_text_around_the_json_is_parsed(self):
        self.reply_with('Sure! Here you go:\n{"options": [{"name": "Wrapped"}]}\nHope that helps.')
        res = self.client.post("/api/options", json={"trip": {}, "decide": "where"})
        self.assertEqual(res.get_json()["options"][0]["name"], "Wrapped")

    def test_bad_json_is_retried_once(self):
        self.reply_with('{"options": [', {"options": [{"name": "Second try"}]})
        res = self.client.post("/api/options", json={"trip": {}, "decide": "where"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["options"][0]["name"], "Second try")
        self.assertEqual(self.ai.call_count, 2)

    def test_bad_json_twice_is_a_friendly_502(self):
        self.reply_with("not json", "still not json")
        res = self.client.post("/api/options", json={"trip": {}, "decide": "where"})
        self.assertEqual(res.status_code, 502)
        self.assertIn("valid JSON", res.get_json()["error"])
        self.assertEqual(self.ai.call_count, 2)

    def test_out_of_credits_is_402(self):
        self.reply_with(ai_reply("", status=402))
        res = self.client.post("/api/options", json={"trip": {}, "decide": "where"})
        self.assertEqual(res.status_code, 402)
        self.assertIn("out of credits", res.get_json()["error"])

    def test_ai_server_error_is_502(self):
        self.reply_with(ai_reply("", status=500))
        res = self.client.post("/api/options", json={"trip": {}, "decide": "where"})
        self.assertEqual(res.status_code, 502)

    def test_network_failure_is_500_without_internals(self):
        self.ai.side_effect = requests.ConnectionError("secret-host.internal refused")
        res = self.client.post("/api/options", json={"trip": {}, "decide": "where"})
        self.assertEqual(res.status_code, 500)
        self.assertNotIn("secret-host", res.get_json()["error"])

    def test_missing_api_key_never_calls_the_ai(self):
        with mock.patch.dict(os.environ, {"OPENROUTER_API_KEY": ""}):
            res = self.client.post("/api/options", json={"trip": {}, "decide": "where"})
        self.assertEqual(res.status_code, 500)
        self.assertEqual(self.ai.call_count, 0)

    def test_api_key_goes_only_in_the_header(self):
        self.reply_with({"options": []})
        self.client.post("/api/options", json={"trip": {}, "decide": "where"})
        call = self.ai.call_args_list[0]
        self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer test-key")
        self.assertNotIn("test-key", json.dumps(call.kwargs["json"]))

    def test_unknown_decision_is_400_without_ai_call(self):
        for body in [{"trip": {}, "decide": "nope"}, {"trip": {}}, {"decide": "where"}]:
            self.assertEqual(self.client.post("/api/options", json=body).status_code, 400, body)
        self.assertEqual(self.ai.call_count, 0)


# ---------- /api/compare ----------

class CompareRouteTest(FakeAITest):
    TABLE = {"columns": ["Guatemala", "Belize"], "rows": [{"label": "Rough total cost", "values": ["$1,200", "$1,900"]}],
             "tradeoff": "Belize costs more."}

    def test_normal_reply_is_returned(self):
        self.reply_with(self.TABLE)
        res = self.client.post("/api/compare", json={"trip": {}, "decide": "where", "options": ["Guatemala", "Belize"]})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json(), self.TABLE)

    def test_shortlist_is_numbered_in_order(self):
        self.reply_with(self.TABLE)
        self.client.post("/api/compare", json={"trip": {}, "decide": "where", "options": ["Guatemala", "Belize", "Peru"]})
        text = self.prompt()
        self.assertIn("Shortlist (3 options, in this order):\n  1. Guatemala\n  2. Belize\n  3. Peru", text)
        self.assertIn("exactly 3 entries", text)

    def test_names_with_commas_stay_whole(self):
        self.reply_with(self.TABLE)
        self.client.post("/api/compare", json={"trip": {}, "decide": "stay",
                                               "options": ["Guesthouse, San Felipe", "Hostel, Centro"]})
        self.assertIn("1. Guesthouse, San Felipe\n  2. Hostel, Centro", self.prompt())

    def test_shortlist_must_be_2_or_3_without_ai_call(self):
        for options in [[], ["one"], ["a", "b", "c", "d"], "ab", None]:
            res = self.client.post("/api/compare", json={"trip": {}, "decide": "where", "options": options})
            self.assertEqual(res.status_code, 400, options)
        self.assertEqual(self.ai.call_count, 0)

    def test_unknown_decision_is_400(self):
        res = self.client.post("/api/compare", json={"trip": {}, "decide": "nope", "options": ["a", "b"]})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.ai.call_count, 0)

    def test_ai_failure_is_friendly(self):
        self.reply_with("nope", "nope")
        res = self.client.post("/api/compare", json={"trip": {}, "decide": "where", "options": ["a", "b"]})
        self.assertEqual(res.status_code, 502)


# ---------- /api/next ----------

class NextRouteTest(FakeAITest):

    def test_normal_reply_keeps_keys(self):
        self.reply_with({"suggestions": [{"category": "where", "reason": "Everything depends on it"}]})
        res = self.client.post("/api/next", json={"trip": {}})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["suggestions"], [{"category": "where", "reason": "Everything depends on it"}])

    def test_labels_are_mapped_back_to_keys(self):
        self.reply_with({"suggestions": [{"category": "When (dates / time of year)", "reason": "r"},
                                         {"category": "Accommodation", "reason": "r"},
                                         {"category": "  WHERE ", "reason": "r"}]})
        data = self.client.post("/api/next", json={"trip": {}}).get_json()
        self.assertEqual([s["category"] for s in data["suggestions"]], ["when", "stay", "where"])

    def test_only_undecided_categories_are_offered(self):
        self.reply_with({"suggestions": []})
        self.client.post("/api/next", json={"trip": {"decided": {"where": "Guatemala", "when": "April"}}})
        offered = self.prompt().split("Still undecided: ")[1].split("\n")[0]
        self.assertNotIn("where (", offered)
        self.assertNotIn("when (", offered)
        self.assertIn("budget (", offered)

    def test_everything_decided_returns_empty_without_ai_call(self):
        decided = {k: "x" for k in app_module.CATEGORIES}
        res = self.client.post("/api/next", json={"trip": {"decided": decided}})
        self.assertEqual(res.get_json(), {"suggestions": []})
        self.assertEqual(self.ai.call_count, 0)

    def test_brief_asks_for_a_short_phrase(self):
        # The calendar's Start page sends brief=true.
        self.reply_with({"suggestions": []}, {"suggestions": []})
        self.client.post("/api/next", json={"trip": {}, "brief": True})
        self.client.post("/api/next", json={"trip": {}})
        self.assertIn("6-10 words", self.prompt(0))
        self.assertNotIn("6-10 words", self.prompt(1))
        self.assertIn("one sentence specific to this trip", self.prompt(1))

    def test_reply_without_suggestions_passes_through(self):
        self.reply_with({"something": "else"})
        res = self.client.post("/api/next", json={"trip": {}})
        self.assertEqual(res.get_json(), {"something": "else"})

    def test_missing_trip_is_400(self):
        self.assertEqual(self.client.post("/api/next", json={}).status_code, 400)
        self.assertEqual(self.ai.call_count, 0)


# ---------- /api/sandbox ----------

class SandboxRouteTest(FakeAITest):
    PLAN = {"where": "Guatemala", "when": "April", "stay": "  ", "what": "hiking"}

    def test_normal_reply_is_cleaned(self):
        self.reply_with({
            "flights": {"route": "JFK -> GUA", "est_cost": "~$480"},
            "food_per_day": "$15/day", "suggested_days": "9",
            "legs": [{"name": " Antigua ", "nightly": "$35", "items": [
                {"title": "Acatenango hike", "kind": "Activity", "days": 2, "est_cost": "$90"},
                {"title": "Teleport", "kind": "magic", "days": 0, "est_cost": None},
                {"title": "Very long", "kind": "rest", "days": 40},
                {"title": "   ", "kind": "activity"},
            ]}]})
        res = self.client.post("/api/sandbox", json={"plan": self.PLAN})
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["flights"]["est_cost"], 480)
        self.assertEqual((data["food_per_day"], data["suggested_days"]), (15, 9))
        leg = data["legs"][0]
        self.assertEqual((leg["name"], leg["nightly"]), ("Antigua", 35))
        items = leg["items"]
        self.assertEqual([i["title"] for i in items], ["Acatenango hike", "Teleport", "Very long"])  # blank title dropped
        self.assertEqual([i["kind"] for i in items], ["activity", "activity", "rest"])  # unknown kind -> activity
        self.assertEqual([i["days"] for i in items], [2, 1, 5])  # clamped to 1-5
        self.assertEqual([i["est_cost"] for i in items], [90, 0, 0])

    def test_plan_reaches_the_prompt_and_blanks_are_skipped(self):
        self.reply_with({"legs": []})
        self.client.post("/api/sandbox", json={"plan": self.PLAN})
        text = self.prompt()
        self.assertIn("- Where: Guatemala", text)
        self.assertIn("- What they want to do: hiking", text)
        self.assertNotIn("Stay style", text)
        self.assertIn("Split the trip into 2-4 legs", text)

    def test_empty_plan_says_nothing_yet(self):
        self.reply_with({"legs": []})
        self.client.post("/api/sandbox", json={})
        self.assertIn("- Nothing yet", self.prompt())

    def test_one_leg_asks_only_for_new_items_there(self):
        self.reply_with({"legs": []})
        self.client.post("/api/sandbox", json={"plan": self.PLAN, "leg": "Antigua", "exclude": ["Acatenango hike"]})
        text = self.prompt()
        self.assertIn('Only suggest NEW items for the "Antigua" leg', text)
        self.assertIn("Do not repeat these, they already have them: Acatenango hike", text)

    def test_exclude_list_is_capped(self):
        self.reply_with({"legs": []})
        exclude = [f"item{i}-" + "x" * 100 for i in range(100)] + ["", None]  # ~11 KB, under the 20 KB body cap
        self.client.post("/api/sandbox", json={"plan": {}, "exclude": exclude})
        avoid = self.prompt().split("they already have them: ")[1].split("\n")[0]
        names = avoid.split("; ")
        self.assertEqual(len(names), 60)
        self.assertTrue(all(len(n) <= 80 for n in names))

    def test_missing_or_odd_fields_get_defaults(self):
        self.reply_with({"flights": "JFK", "legs": [{"items": [{"title": "Walk"}]}]})
        data = self.client.post("/api/sandbox", json={"plan": {}}).get_json()
        self.assertIsNone(data["flights"])
        self.assertIsNone(data["suggested_days"])
        self.assertEqual(data["legs"][0]["name"], "Trip")
        self.assertEqual(data["legs"][0]["items"][0], {"title": "Walk", "kind": "activity", "days": 1,
                                                       "est_cost": 0, "why": "", "watch_out": ""})

    def test_non_object_body_is_400_without_ai_call(self):
        self.assertEqual(self.client.post("/api/sandbox", json=["x"]).status_code, 400)
        self.assertEqual(self.ai.call_count, 0)


# ---------- /api/trips (normal save; the rest is in test_app.SavedTripsTest) ----------

class TripSaveRouteTest(unittest.TestCase):
    TRIP_ID = "3f2b8c1e-4a5d-4e6f-9a7b-1c2d3e4f5a6b"

    def setUp(self):
        app_module.limiter.reset()
        self.client = app_module.app.test_client()
        for name, value in [("SUPABASE_URL", "https://dev.example.supabase.co"), ("SUPABASE_SECRET_KEY", "test-secret")]:
            p = mock.patch.object(app_module, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.reply = [{"id": self.TRIP_ID}]
        req = mock.patch.object(app_module.requests, "request", side_effect=self.fake_request)
        self.db = req.start()
        self.addCleanup(req.stop)

    def fake_request(self, method, url, **kwargs):
        res = mock.Mock(content=b"x")
        res.json.return_value = self.reply
        res.raise_for_status.return_value = None
        return res

    def test_save_updates_only_that_trip_with_clean_fields(self):
        trip = {"origin": "NYC", "rejected": {"where": {"options": ["Belize"], "feedback": []}}, "isAdmin": True}
        res = self.client.put(f"/api/trips/{self.TRIP_ID}", json={"trip": trip})
        self.assertEqual((res.status_code, res.get_json()), (200, {"ok": True}))
        method, url = self.db.call_args.args
        kwargs = self.db.call_args.kwargs
        self.assertEqual(method, "PATCH")
        self.assertTrue(url.endswith("/rest/v1/trips"))
        self.assertEqual(kwargs["params"]["id"], f"eq.{self.TRIP_ID}")
        self.assertEqual(kwargs["json"]["state"], {"origin": "NYC", "rejected": trip["rejected"]})
        self.assertIn("updated_at", kwargs["json"])

    def test_uppercase_id_is_normalized(self):
        self.client.put(f"/api/trips/{self.TRIP_ID.upper()}", json={"trip": {}})
        self.assertEqual(self.db.call_args.kwargs["params"]["id"], f"eq.{self.TRIP_ID}")

    def test_trip_that_is_not_an_object_is_400(self):
        for body in [{"trip": ["a"]}, {"trip": "x"}, {"trip": None}]:
            self.assertEqual(self.client.put(f"/api/trips/{self.TRIP_ID}", json=body).status_code, 400, body)
        self.assertEqual(self.db.call_count, 0)


if __name__ == "__main__":
    unittest.main()
