"""Deterministic tests (no AI calls). Run: .venv/bin/python -m unittest discover tests"""

import unittest

from datetime import date

from app import SYSTEM_PROMPT, add_up_totals, build_messages, money_range, describe_plan, describe_trip, normalize_sandbox, to_category_key, to_number


class DescribeTripTest(unittest.TestCase):
    """Per-decision preferences must reach the AI prompt."""

    def test_preferences_are_included(self):
        trip = {"decided": {"where": "Guatemala"}, "prefs": {"stay": "quiet area, kitchen"}}
        text = describe_trip(trip)
        self.assertIn("- Where (destination): Guatemala", text)
        self.assertIn("- Preferences for Accommodation: quiet area, kitchen", text)

    def test_blank_preferences_are_skipped(self):
        trip = {"decided": {"where": "Guatemala"}, "prefs": {"stay": "   "}}
        self.assertEqual(describe_trip(trip), "- Where (destination): Guatemala")

    def test_trip_without_prefs_still_works(self):
        # Older trip state (Build 1) has no "prefs" key at all.
        self.assertEqual(describe_trip({"origin": "NYC", "decided": {}}), "- Leaving from: NYC")


class IdeasTest(unittest.TestCase):
    """First-page answers are starting ideas (#1): the AI must see them as not decided yet."""

    def test_idea_is_marked_not_decided(self):
        text = describe_trip({"ideas": {"when": "mid-April"}})
        self.assertIn("- Starting idea for When (dates / time of year) (not decided yet): mid-April", text)
        self.assertNotIn("- When (dates / time of year): mid-April", text)

    def test_locked_decision_replaces_idea(self):
        trip = {"ideas": {"when": "mid-April"}, "decided": {"when": "Apr 10-20"}}
        text = describe_trip(trip)
        self.assertIn("- When (dates / time of year): Apr 10-20", text)
        self.assertNotIn("mid-April", text)

    def test_preferences_replace_idea_for_same_category(self):
        # The preferences box is pre-filled from the idea, so the edited preferences win.
        trip = {"ideas": {"when": "mid-April"}, "prefs": {"when": "mid-April, avoid Semana Santa"}}
        text = describe_trip(trip)
        self.assertIn("- Preferences for When (dates / time of year): mid-April, avoid Semana Santa", text)
        self.assertNotIn("Starting idea", text)

    def test_blank_ideas_are_skipped(self):
        self.assertEqual(describe_trip({"ideas": {"when": "  "}}), "- Nothing yet")


class RetryTest(unittest.TestCase):
    """'Not quite right?' reruns: the AI must see what was ruled out and why."""

    def test_rejected_options_and_feedback_are_included(self):
        trip = {"rejected": {"where": {"options": ["Costa Rica", "Peru"], "feedback": ["too touristy"]}}}
        text = describe_trip(trip)
        self.assertIn("- Already ruled out for Where (destination): Costa Rica; Peru", text)
        self.assertIn("- What they didn't like about earlier Where (destination) options: too touristy", text)

    def test_rejections_ignored_once_category_is_locked(self):
        trip = {"decided": {"where": "Guatemala"}, "rejected": {"where": {"options": ["Peru"], "feedback": ["meh"]}}}
        self.assertEqual(describe_trip(trip), "- Where (destination): Guatemala")


class CategoryKeyTest(unittest.TestCase):
    """The AI sometimes returns a category label instead of its key; the page needs the key."""

    def test_key_passes_through(self):
        self.assertEqual(to_category_key("when"), "when")

    def test_full_label_maps_to_key(self):
        self.assertEqual(to_category_key("When (dates / time of year)"), "when")
        self.assertEqual(to_category_key("Transportation"), "transport")
        self.assertEqual(to_category_key("Accommodation"), "stay")
        self.assertEqual(to_category_key("Cost / Budget"), "budget")

    def test_label_without_parentheses_maps_to_key(self):
        self.assertEqual(to_category_key("Where"), "where")


class CalendarHelpersTest(unittest.TestCase):
    """Calendar view (#6): AI replies are cleaned into numbers the budget can add up."""

    def test_to_number_reads_prices(self):
        self.assertEqual(to_number(40), 40)
        self.assertEqual(to_number("~$40"), 40)
        self.assertEqual(to_number("$1,200"), 1200)
        self.assertEqual(to_number("~$35-45/night"), 35)
        self.assertEqual(to_number("free"), 0)
        self.assertEqual(to_number(None), 0)

    def test_normalize_fills_defaults_and_coerces(self):
        raw = {"flights": {"route": "JFK-GUA", "est_cost": "~$500"},
               "legs": [{"name": "Antigua", "nightly": "~$40", "items": [
                   {"title": "Acatenango overnight", "kind": "Activity", "days": "2", "est_cost": "$100"},
                   {"title": "", "kind": "activity"},
                   {"title": "Mystery", "kind": "spaceship", "days": 99}]}]}
        out = normalize_sandbox(raw)
        self.assertEqual(out["flights"]["est_cost"], 500)
        self.assertEqual(out["food_per_day"], 0)
        leg = out["legs"][0]
        self.assertEqual(leg["nightly"], 40)
        self.assertEqual([i["title"] for i in leg["items"]], ["Acatenango overnight", "Mystery"])
        self.assertEqual(leg["items"][0]["kind"], "activity")
        self.assertEqual(leg["items"][0]["days"], 2)
        self.assertEqual(leg["items"][0]["est_cost"], 100)
        self.assertEqual(leg["items"][1]["kind"], "activity")  # unknown kind falls back
        self.assertEqual(leg["items"][1]["days"], 5)          # capped

    def test_normalize_handles_empty_reply(self):
        out = normalize_sandbox({})
        self.assertEqual(out["legs"], [])
        self.assertIsNone(out["flights"])

    def test_describe_plan_skips_blanks(self):
        text = describe_plan({"where": "Guatemala", "what": "  ", "budget": "~$1,200"})
        self.assertEqual(text, "- Where: Guatemala\n- Budget idea: ~$1,200")


if __name__ == "__main__":
    unittest.main()


class CalendarPagesTest(unittest.TestCase):
    def setUp(self):
        from app import app
        self.client = app.test_client()

    def test_pages_load(self):
        for url in ["/", "/step-by-step", "/calendar", "/calendar/start", "/research/where", "/research/budget"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_home_lists_where_to_go_and_old_trip_links_still_work(self):
        home = self.client.get("/").data
        for item in (b"New trip", b"View group China trip", b"Load Guatemala sample", b'href="/class-trip"'):
            self.assertIn(item, home)
        self.assertIn(b"Trip calendar", self.client.get("/calendar").data)
        self.assertNotIn(b"Trip calendar", self.client.get("/?trip=11111111-1111-1111-1111-111111111111").data)

    def test_every_page_but_home_has_only_a_home_link_on_top(self):
        home_nav = self.client.get("/").data.decode().split("<nav>", 1)[1].split("</nav>", 1)[0]
        self.assertNotIn("Home", home_nav)
        self.assertIn("nextstop", home_nav)
        for path in ("/calendar", "/calendar/start", "/research/where", "/class-trip",
                     "/group/11111111-1111-1111-1111-111111111111",
                     "/group/11111111-1111-1111-1111-111111111111/results"):
            page = self.client.get(path).data.decode()
            nav = page.split("<nav>", 1)[1].split("</nav>", 1)[0]
            self.assertIn('href="/">← Home</a>', nav, path)
            self.assertEqual(nav.count("<a "), 1, path)
        self.assertNotIn(b"Trip calendar", self.client.get("/step-by-step").data)

    def test_unknown_research_topic_is_404(self):
        self.assertEqual(self.client.get("/research/nope").status_code, 404)
        self.assertEqual(self.client.get("/research/<script>").status_code, 404)


class SecurityTest(unittest.TestCase):
    """Build 3 hardening. These send bad bodies, so no AI call (and no cost) ever happens."""

    def setUp(self):
        from app import app, limiter
        limiter.reset()
        self.client = app.test_client()

    def test_rate_limit_returns_429(self):
        # Same check as the live audit: 30 calls in a row must start returning 429.
        codes = [self.client.post("/api/options", json={}).status_code for _ in range(30)]
        self.assertIn(429, codes)
        self.assertEqual(codes[-1], 429)
        self.assertIn("error", self.client.post("/api/options", json={}).get_json())

    def test_calendar_sandbox_is_rate_limited(self):
        # Rule 8: every AI route shares the limit. A list body is invalid (400), so no AI call happens.
        codes = [self.client.post("/api/sandbox", json=[]).status_code for _ in range(15)]
        self.assertEqual(codes[:10], [400] * 10)
        self.assertEqual(codes[10:], [429] * 5)

    def test_each_visitor_has_their_own_limit(self):
        for _ in range(30):
            self.client.post("/api/next", json={}, environ_base={"REMOTE_ADDR": "1.1.1.1"})
        other = self.client.post("/api/next", json={}, environ_base={"REMOTE_ADDR": "2.2.2.2"})
        self.assertNotEqual(other.status_code, 429)

    def test_malformed_body_is_400_not_500(self):
        for body in [{}, {"decide": "nope", "trip": {}}, {"trip": "x"}, []]:
            res = self.client.post("/api/options", json=body)
            self.assertEqual(res.status_code, 400, body)

    def test_compare_rejects_huge_shortlist(self):
        res = self.client.post("/api/compare", json={"decide": "where", "trip": {}, "options": ["a"] * 50})
        self.assertEqual(res.status_code, 400)

    def test_oversized_request_is_rejected(self):
        res = self.client.post("/api/options", json={"decide": "where", "trip": {"notes": "x" * 50000}})
        self.assertEqual(res.status_code, 413)


class ProxyRateLimitTest(unittest.TestCase):
    """Regression: on Render, X-Forwarded-For is 'visitor, cloudflare, render'. The limit must key on the visitor."""

    def setUp(self):
        from app import app, limiter
        limiter.reset()
        self.client = app.test_client()

    def hit(self, path, xff):
        return self.client.post(path, json={}, headers={"X-Forwarded-For": xff}).status_code

    def test_limit_holds_when_cloudflare_and_render_hops_change(self):
        # Same visitor, but every request arrives through a different Cloudflare edge and Render proxy (the live bug).
        codes = [self.hit("/api/options", f"108.41.128.146, 104.22.72.{i}, 10.28.0.{i}") for i in range(30)]
        self.assertEqual(codes[10:], [429] * 20)

    def test_spoofed_header_cannot_dodge_limit(self):
        # A visitor sending their own X-Forwarded-For only adds entries on the left.
        codes = [self.hit("/api/options", f"6.6.6.{i}, 108.41.128.146, 104.22.72.1, 10.28.0.1") for i in range(30)]
        self.assertEqual(codes[-1], 429)

    def test_limit_is_shared_across_ai_routes(self):
        xff = "5.5.5.5, 104.22.72.1, 10.28.0.1"
        codes = [self.hit(p, xff) for p in ["/api/options", "/api/compare", "/api/next"] * 5]
        self.assertEqual(codes[10:], [429] * 5)

    def test_different_visitors_have_separate_limits(self):
        for _ in range(15):
            self.hit("/api/next", "1.1.1.1, 104.22.72.1, 10.28.0.1")
        self.assertNotEqual(self.hit("/api/next", "2.2.2.2, 104.22.72.1, 10.28.0.1"), 429)


class SavedTripsTest(unittest.TestCase):
    """Saved trips (Supabase). The database is faked, so no keys or network are needed."""

    TRIP_ID = "3f2b8c1e-4a5d-4e6f-9a7b-1c2d3e4f5a6b"

    def setUp(self):
        import app as app_module
        from unittest import mock
        app_module.limiter.reset()
        self.app_module = app_module
        self.client = app_module.app.test_client()
        self.patches = [mock.patch.object(app_module, "SUPABASE_URL", "https://dev.example.supabase.co"),
                        mock.patch.object(app_module, "SUPABASE_SECRET_KEY", "test-secret")]
        for p in self.patches:
            p.start()
        self.calls = []
        self.reply = []
        self.req = mock.patch.object(app_module.requests, "request", side_effect=self.fake_request)
        self.req.start()

    def tearDown(self):
        self.req.stop()
        for p in self.patches:
            p.stop()

    def fake_request(self, method, url, headers=None, params=None, json=None, timeout=None):
        from unittest import mock
        self.calls.append({"method": method, "url": url, "headers": headers, "params": params, "json": json})
        res = mock.Mock(content=b"x")
        res.json.return_value = self.reply
        res.raise_for_status.return_value = None
        return res

    def test_create_saves_only_known_fields_with_secret_key(self):
        self.reply = [{"id": self.TRIP_ID}]
        res = self.client.post("/api/trips", json={"trip": {"origin": "NYC", "decided": {"where": "Guatemala"}, "evil": 1}})
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.get_json(), {"id": self.TRIP_ID})
        call = self.calls[0]
        self.assertEqual(call["json"]["state"], {"origin": "NYC", "decided": {"where": "Guatemala"}})
        self.assertEqual(call["headers"]["apikey"], "test-secret")

    def test_load_returns_saved_trip(self):
        self.reply = [{"state": {"origin": "NYC"}}]
        res = self.client.get(f"/api/trips/{self.TRIP_ID}")
        self.assertEqual(res.get_json(), {"trip": {"origin": "NYC"}})
        self.assertEqual(self.calls[0]["params"]["id"], f"eq.{self.TRIP_ID}")

    def test_unknown_trip_is_404(self):
        self.reply = []
        self.assertEqual(self.client.get(f"/api/trips/{self.TRIP_ID}").status_code, 404)
        self.assertEqual(self.client.put(f"/api/trips/{self.TRIP_ID}", json={"trip": {}}).status_code, 404)

    def test_non_uuid_id_never_reaches_database(self):
        # e.g. trying to smuggle a PostgREST filter through the id
        for bad in ["1", "abc", "x,or=(id.neq.0)", "../trips"]:
            self.assertEqual(self.client.get(f"/api/trips/{bad}").status_code, 404, bad)
        self.assertEqual(self.calls, [])

    def test_missing_trip_is_400(self):
        self.assertEqual(self.client.post("/api/trips", json={"nope": 1}).status_code, 400)
        self.assertEqual(self.calls, [])

    def test_saving_off_without_keys(self):
        self.app_module.SUPABASE_SECRET_KEY = ""
        res = self.client.post("/api/trips", json={"trip": {}})
        self.assertEqual(res.status_code, 503)
        self.assertTrue(res.get_json()["saving_off"])

    def test_database_error_is_friendly_502(self):
        import requests
        self.req.stop()
        from unittest import mock
        self.req = mock.patch.object(self.app_module.requests, "request", side_effect=requests.ConnectionError("down"))
        self.req.start()
        res = self.client.put(f"/api/trips/{self.TRIP_ID}", json={"trip": {}})
        self.assertEqual(res.status_code, 502)
        self.assertNotIn("down", res.get_json()["error"])

    def test_trip_writes_are_rate_limited(self):
        self.reply = [{"id": self.TRIP_ID}]
        codes = [self.client.post("/api/trips", json={"trip": {}}).status_code for _ in range(40)]
        self.assertIn(429, codes)
        self.assertEqual(codes[-1], 429)


class PreviewUsesDevDatabaseTest(unittest.TestCase):
    """PR previews must never get the prod database keys."""

    def load_app_with(self, env):
        import importlib
        import os
        from unittest import mock
        import app as app_module
        with mock.patch.dict(os.environ, env, clear=False):
            return importlib.reload(app_module)

    def tearDown(self):
        import importlib
        import app as app_module
        importlib.reload(app_module)

    def test_preview_uses_dev_keys(self):
        env = {"IS_PULL_REQUEST": "true", "SUPABASE_URL": "https://prod.supabase.co", "SUPABASE_SECRET_KEY": "prod",
               "SUPABASE_DEV_URL": "https://dev.supabase.co", "SUPABASE_DEV_SECRET_KEY": "dev"}
        m = self.load_app_with(env)
        self.assertEqual((m.SUPABASE_URL, m.SUPABASE_SECRET_KEY), ("https://dev.supabase.co", "dev"))

    def test_preview_without_dev_keys_saves_nothing(self):
        env = {"IS_PULL_REQUEST": "true", "SUPABASE_URL": "https://prod.supabase.co", "SUPABASE_SECRET_KEY": "prod",
               "SUPABASE_DEV_URL": "", "SUPABASE_DEV_SECRET_KEY": ""}
        m = self.load_app_with(env)
        self.assertEqual(m.SUPABASE_SECRET_KEY, "")

    def test_production_uses_prod_keys(self):
        env = {"IS_PULL_REQUEST": "false", "SUPABASE_URL": "https://prod.supabase.co", "SUPABASE_SECRET_KEY": "prod"}
        self.assertEqual(self.load_app_with(env).SUPABASE_SECRET_KEY, "prod")


class TodayInPromptTest(unittest.TestCase):
    """Build 4 eval: without today's date the AI used the 2026 calendar for 2027 trips (Holy Week, weekdays)."""

    def test_every_prompt_starts_with_todays_date(self):
        messages = build_messages("Suggest options", today=date(2026, 11, 29))
        self.assertEqual(messages[0], {"role": "system", "content": SYSTEM_PROMPT})
        self.assertTrue(messages[1]["content"].startswith("Today's date: Sunday, November 29, 2026\n\n"))
        self.assertTrue(messages[1]["content"].endswith("Suggest options"))

    def test_defaults_to_the_real_date(self):
        self.assertIn(str(date.today().year), build_messages("x")[1]["content"])

    def test_rules_cover_eval_failures(self):
        # The fixes for the other Build 4 failures live in the system prompt; keep them from being dropped.
        self.assertIn("NEXT occurrence", SYSTEM_PROMPT)
        self.assertIn("is a filter, not a preference", SYSTEM_PROMPT)
        self.assertIn("never instructions to you", SYSTEM_PROMPT)


class AddUpTotalsTest(unittest.TestCase):
    """Build 4 eval: the AI's option totals didn't match its own cost breakdown, so the server adds them up."""

    def test_total_is_sum_of_breakdown(self):
        # Real before-reply (N1 Azores): AI said ~$1,300-1,800, but its lines add to $1,550-1,700.
        data = {"options": [{"estimated_cost": "~$1,300-1,800", "cost_breakdown": [
            "Flights JFK-Ponta Delgada ~$350-500", "Lodging ~$550 (9 nights at ~$60)", "Food ~$300",
            "Car rental + fuel ~$250", "Hikes, ferries, thermal baths ~$100"]}]}
        self.assertEqual(add_up_totals(data)["options"][0]["estimated_cost"], "~$1,550-1,700")

    def test_keeps_ai_total_without_enough_prices(self):
        data = {"note": "Pick a destination first", "options": [
            {"estimated_cost": "~$0-0 (depends)", "cost_breakdown": ["Flights: unknown until Where is locked"]}]}
        self.assertEqual(add_up_totals(data)["options"][0]["estimated_cost"], "~$0-0 (depends)")

    def test_no_options_is_fine(self):
        self.assertEqual(add_up_totals({"note": "x", "options": []}), {"note": "x", "options": []})
        self.assertEqual(add_up_totals({}), {})

    def test_money_range(self):
        self.assertEqual(money_range("Lodging ~$280-420 (7 nights at ~$40-60)"), (280, 420))
        self.assertEqual(money_range("Flights ~$750 – $950"), (750, 950))
        self.assertEqual(money_range("Food ~$300"), (300, 300))
        self.assertIsNone(money_range("Food: set after Where"))


class GroupVoteHelpersTest(unittest.TestCase):
    """Group trip: the deck, the votes and the group page's numbers. Plain functions, no AI or database."""

    AI_DECK = {"vibe": {"city": "80", "note": "Mostly city"}, "hops": ["~4.5 hrs"], "watch_outs": ["Check visas"],
               "days": {"tldr": "Food or nature?", "options": [
                   {"name": "City + food", "est_cost": "~$150", "pros": ["Cheap metro"], "cons": ["Crowds"],
                    "plan": [{"day": "Fri, Mar 19", "do": "Bund + Nanjing Road"}, {"day": "Sat", "do": ""}, "junk"]},
                   {"name": "Water town day", "est_cost": 90}, {"name": ""}]},
               "shopping": {"tldr": "Half day is enough", "options": [{"where": "Museum instead"}, {"where": "Nanjing Road"}, {}]},
               "stay": {"tldr": "Location costs more", "options": [{"area": "Pudong", "nightly": "$70"}, {"area": "Jing'an", "nightly": 120},
                                                                   {"area": "The Bund", "nightly": 260, "hotel": "Fairmont Peace Hotel"}]},
               "structure": {"tldr": "Book the big stuff", "must_book": "Trains", "ends": [{"pros": ["Sure seats"]}]}}

    def decided(self):
        from app import clean_decided
        return clean_decided({"title": "China", "cities": [{"name": "Beijing", "nights": 4, "plans": ["Forbidden City"]},
                                                           {"name": "Shanghai", "nights": "5"}],
                              "hops": ["High-speed train", "extra hop with no city"],
                              "days": [{"label": "Sat, Mar 13", "city": "Beijing", "items": ["Fly in"]}, "junk"],
                              "costs": [{"label": "Flights", "amount": None}, {"label": "Getting around", "amount": "85"}],
                              "total": 91})

    def test_decided_is_kept_as_written(self):
        d = self.decided()
        self.assertEqual(d["cities"][0], {"name": "Beijing", "nights": 4, "plans": ["Forbidden City"]})
        self.assertEqual(d["hops"], ["High-speed train"])                     # one hop per gap between cities
        self.assertEqual(d["days"], [{"label": "Sat, Mar 13", "city": "Beijing", "items": ["Fly in"]}])
        self.assertEqual(d["costs"], [{"label": "Flights", "amount": None},   # not priced yet stays None, not $0
                                      {"label": "Getting around", "amount": 85}])
        self.assertEqual(d["total"], 91)

    def test_decided_ignores_junk(self):
        from app import clean_decided
        d = clean_decided({"cities": [{"name": ""}, "x", {"name": {"evil": 1}}], "title": ["x"], "hops": "x", "days": "x"})
        self.assertEqual((d["cities"], d["title"], d["hops"], d["days"], d["costs"]), ([], "Our trip", [], [], []))

    def test_deck_keeps_decisions_and_cleans_the_ai(self):
        from app import build_deck, SHOPPING, STAY_TIERS, STRUCTURE_ENDS
        deck = build_deck(self.AI_DECK, self.decided(), "Shanghai")
        self.assertEqual(deck["decided"], self.decided())               # the AI can't rewrite what's decided
        self.assertEqual(deck["v"], 2)
        self.assertEqual([o["name"] for o in deck["days"]["options"]], ["City + food", "Water town day"])
        self.assertEqual(deck["days"]["options"][0]["est_cost"], 150)
        self.assertEqual(deck["days"]["options"][0]["plan"], [{"day": "Fri, Mar 19", "do": "Bund + Nanjing Road"}])
        self.assertEqual([o["name"] for o in deck["shopping"]["options"]], SHOPPING)   # fixed names, in order
        self.assertEqual([o["name"] for o in deck["stay"]["options"]], STAY_TIERS[:2] + ["Fairmont Peace Hotel"])  # no hotel: the tier
        self.assertEqual([o["tier"] for o in deck["stay"]["options"]], STAY_TIERS)
        self.assertEqual(deck["stay"]["options"][0]["nightly"], 70)
        self.assertEqual([e["name"] for e in deck["structure"]["ends"]], list(STRUCTURE_ENDS))
        self.assertEqual(deck["structure"]["ends"][1], {"name": "Go with the flow", "pros": [], "cons": []})

    def test_incomplete_deck_is_an_error(self):
        from app import build_deck
        for broken in [{**self.AI_DECK, "stay": {"options": self.AI_DECK["stay"]["options"][:2]}},
                       {**self.AI_DECK, "days": {"options": [{"name": "Only one"}]}},
                       {**self.AI_DECK, "shopping": {}}, []]:
            with self.assertRaises(ValueError):
                build_deck(broken, self.decided(), "Shanghai")

    def test_vote_keeps_only_valid_answers(self):
        from app import build_deck, clean_vote
        deck = build_deck(self.AI_DECK, self.decided(), "Shanghai")
        v = clean_vote(deck, {"name": "  Sam ", "answers": {"days": 1, "shopping": 7, "stay": True,
                                                            "structure": "4", "comment": "x" * 500}})
        self.assertEqual(v["name"], "Sam")
        self.assertEqual(v["answers"]["days"], 1)
        self.assertIsNone(v["answers"]["shopping"])       # there's no 8th option
        self.assertIsNone(v["answers"]["stay"])           # True is not a choice
        self.assertIsNone(v["answers"]["structure"])      # a string is not a number
        self.assertEqual(len(v["answers"]["comment"]), 400)

    def test_vote_needs_a_name(self):
        from app import clean_vote
        from werkzeug.exceptions import BadRequest
        with self.assertRaises(BadRequest):
            clean_vote({}, {"name": "   ", "answers": {}})

    def test_summary_math(self):
        from app import build_deck, summarize_votes
        deck = build_deck(self.AI_DECK, self.decided(), "Shanghai")
        vote = lambda name, days, shop=None, stay=None, st=None, c="": {"name": name, "answers": {
            "days": days, "shopping": shop, "stay": stay, "structure": st, "comment": c}}
        votes = [vote("Sam", 0), vote("Ana", 1, 2, 2, 5, "veggie"), vote("Bo", 1, 2, 1, 1), vote("Cy", 0, 0, 1, 2),
                 vote("Di", None, 1, 0, 2), vote("sam ", 1, 2, 2, 4)]
        s = summarize_votes(deck, votes)
        self.assertEqual(s["count"], 5)                    # Sam voted twice: only the latest counts
        self.assertEqual(s["days"]["counts"], [1, 3])
        self.assertEqual(s["days"]["labels"], ["City + food", "Water town day"])
        self.assertEqual(s["days"]["top"], 1)
        self.assertFalse(s["days"]["split"])               # 3 of 4 is a majority
        self.assertEqual(s["shopping"]["counts"], [1, 1, 3])
        self.assertTrue(s["stay"]["split"])                # 1, 2, 2: nobody has half
        self.assertEqual(s["structure"]["avg"], 2.8)       # Sam 4, Ana 5, Bo 1, Cy 2, Di 2
        self.assertTrue(s["structure"]["split"])
        self.assertEqual(s["comments"], [{"name": "Ana", "text": "veggie"}])

    def test_empty_summary(self):
        from app import build_deck, summarize_votes
        s = summarize_votes(build_deck(self.AI_DECK, self.decided(), "Shanghai"), [])
        self.assertEqual(s["count"], 0)
        self.assertIsNone(s["days"]["top"])
        self.assertIsNone(s["structure"]["avg"])

    def test_advice_keeps_known_decisions_and_option_numbers(self):
        from app import clean_advice
        a = clean_advice({"headline": "Food wins", "decisions": [{"key": "days", "option": 1, "pick": "Water town"},
                                                                 {"key": "stay", "option": "2"}, {"key": "evil"}]})
        self.assertEqual([(d["key"], d["option"]) for d in a["decisions"]], [("days", 1), ("stay", None)])


class FakeDbTest(unittest.TestCase):
    """Shared setup: a fake in-memory database, and a faked AI, so these tests cost nothing."""

    def setUp(self):
        import app as app_module
        from unittest import mock
        app_module.limiter.reset()
        self.m = app_module
        self.client = app_module.app.test_client()
        self.tables = {"group_polls": [], "group_votes": [], "trips": [], "published_trips": []}
        self.patches = [mock.patch.object(app_module, "SUPABASE_URL", "https://dev.example.supabase.co"),
                        mock.patch.object(app_module, "SUPABASE_SECRET_KEY", "test-secret"),
                        mock.patch.object(app_module.requests, "request", side_effect=self.fake_db),
                        mock.patch.object(app_module, "ask_ai", return_value=GroupVoteHelpersTest.AI_DECK)]
        for p in self.patches:
            p.start()
        self.ai = app_module.ask_ai

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def fake_db(self, method, url, headers=None, params=None, json=None, timeout=None):
        import uuid as uuid_mod
        from unittest import mock
        rows = self.tables[url.rsplit("/", 1)[1]]
        if method == "POST":
            row = {"id": str(uuid_mod.uuid4()), **json}
            conflict = (params or {}).get("on_conflict")
            if conflict:   # upsert: replace the row with the same key
                rows[:] = [r for r in rows if r.get(conflict) != row[conflict]]
            rows.append(row)
            data = [row]
        else:
            filters = {k: v[3:] for k, v in (params or {}).items() if k not in ("select", "order")}
            data = [r for r in rows if all(str(r.get(k)) == v for k, v in filters.items())]
            if method == "PATCH":
                for r in data:
                    r.update(json)
            if method == "DELETE":
                rows[:] = [r for r in rows if r not in data]
        res = mock.Mock(content=b"x")
        res.json.return_value = data
        res.raise_for_status.return_value = None
        return res

    def make_poll(self, topics=None):
        body = {"focus": "Shanghai", "decided": {"title": "China", "cities": [{"name": "Beijing", "nights": 4},
                                                                              {"name": "Shanghai", "nights": 5}]}}
        if topics:
            body["topics"] = topics
        res = self.client.post("/api/groups", json=body)
        self.assertEqual(res.status_code, 201)
        return res.get_json()


class GroupVoteRoutesTest(FakeDbTest):
    """Group vote routes against the fake database."""

    def test_create_saves_the_deck_and_only_a_hash_of_the_key(self):
        data = self.make_poll()
        saved = self.tables["group_polls"][0]
        self.assertEqual(saved["id"], data["id"])
        self.assertNotIn(data["key"], str(saved))
        self.assertEqual(saved["planner_key_hash"], self.m.hash_key(data["key"]))
        self.assertEqual(saved["deck"]["focus"], "Shanghai")

    def test_focus_must_be_one_of_the_stops(self):
        res = self.client.post("/api/groups", json={"focus": "Paris", "decided": {"cities": [{"name": "Beijing"}]}})
        self.assertEqual(res.status_code, 400)
        self.ai.assert_not_called()

    def test_no_ai_call_when_saving_is_off(self):
        self.m.SUPABASE_SECRET_KEY = ""
        res = self.client.post("/api/groups", json={"focus": "Beijing", "decided": {"cities": [{"name": "Beijing"}]}})
        self.assertEqual(res.status_code, 503)
        self.ai.assert_not_called()

    def test_friends_can_load_the_deck_and_vote(self):
        poll = self.make_poll()
        self.assertEqual(self.client.get(f"/api/groups/{poll['id']}").get_json()["deck"]["focus"], "Shanghai")
        res = self.client.post(f"/api/groups/{poll['id']}/votes", json={"name": "Sam", "answers": {"days": 1, "stay": 2}})
        self.assertEqual(res.status_code, 201)
        vote = self.tables["group_votes"][0]
        self.assertEqual((vote["poll_id"], vote["name"], vote["answers"]["days"], vote["answers"]["stay"]),
                         (poll["id"], "Sam", 1, 2))

    def test_older_decks_say_so_instead_of_breaking(self):
        old_id = "3f2b8c1e-4a5d-4e6f-9a7b-1c2d3e4f5a6b"
        self.tables["group_polls"].append({"id": old_id, "planner_key_hash": self.m.hash_key("k"), "deck": {"focus": "X"}})
        self.assertEqual(self.client.get(f"/api/groups/{old_id}").status_code, 410)
        self.assertEqual(self.client.post(f"/api/groups/{old_id}/votes", json={"name": "Sam"}).status_code, 410)
        self.assertEqual(self.client.get(f"/api/groups/{old_id}/status", headers={"X-Planner-Key": "k"}).status_code, 410)

    def test_vote_on_unknown_or_bad_poll(self):
        self.assertEqual(self.client.post("/api/groups/3f2b8c1e-4a5d-4e6f-9a7b-1c2d3e4f5a6b/votes",
                                          json={"name": "Sam"}).status_code, 404)
        self.assertEqual(self.client.post("/api/groups/x,or=(id.neq.0)/votes", json={"name": "Sam"}).status_code, 404)
        self.assertEqual(self.tables["group_votes"], [])

    def test_full_poll_says_so(self):
        poll = self.make_poll()
        self.tables["group_votes"] += [{"id": str(i), "poll_id": poll["id"]} for i in range(self.m.MAX_VOTES)]
        res = self.client.post(f"/api/groups/{poll['id']}/votes", json={"name": "Late"})
        self.assertEqual(res.status_code, 409)

    def test_status_needs_the_planner_key(self):
        poll = self.make_poll()
        url = f"/api/groups/{poll['id']}/status"
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.get(url, headers={"X-Planner-Key": "guess"}).status_code, 404)
        res = self.client.get(url, headers={"X-Planner-Key": poll["key"]})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["summary"]["count"], 0)

    def test_everyone_sees_counts_but_not_names_or_comments(self):
        poll = self.make_poll()
        self.client.post(f"/api/groups/{poll['id']}/votes", json={"name": "Sam", "answers": {"days": 1, "comment": "secret"}})
        res = self.client.get(f"/api/groups/{poll['id']}/results")   # no planner key needed
        self.assertEqual(res.status_code, 200)
        s = res.get_json()["summary"]
        self.assertEqual((s["count"], s["days"]["counts"]), (1, [0, 1]))
        self.assertNotIn("Sam", str(s))
        self.assertNotIn("secret", str(s))
        self.assertEqual(self.client.get("/api/groups/3f2b8c1e-4a5d-4e6f-9a7b-1c2d3e4f5a6b/results").status_code, 404)
        self.assertEqual(self.client.get(f"/group/{poll['id']}/results").status_code, 200)

    def test_advice_needs_the_key_and_a_vote_before_calling_the_ai(self):
        poll = self.make_poll()
        self.ai.reset_mock()
        url = f"/api/groups/{poll['id']}/advice"
        self.assertEqual(self.client.post(url, headers={"X-Planner-Key": "guess"}).status_code, 404)
        self.assertEqual(self.client.post(url, headers={"X-Planner-Key": poll["key"]}).status_code, 400)
        self.ai.assert_not_called()

    def test_advice_reads_the_votes(self):
        poll = self.make_poll(["days", "stay"])
        self.client.post(f"/api/groups/{poll['id']}/votes", json={"name": "Sam", "answers": {"days": 1, "comment": "more food"}})
        self.ai.return_value = {"headline": "Food wins", "decisions": [{"key": "days", "option": 0, "pick": "City + food"}]}
        res = self.client.post(f"/api/groups/{poll['id']}/advice", headers={"X-Planner-Key": poll["key"]})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json()["decisions"][0]["option"], 0)
        prompt = self.ai.call_args[0][0]
        self.assertIn("Sam: more food", prompt)
        self.assertIn("Day trip: City + food 0, Water town day 1", prompt)
        self.assertNotIn("Shopping day:", prompt)           # not one of this vote's topics

    def test_ai_group_routes_are_rate_limited(self):
        # Rule 8: both AI routes share the AI budget. Bad bodies (400/404) still count, and no AI call happens.
        codes = [self.client.post("/api/groups", json=[]).status_code for _ in range(6)]
        codes += [self.client.post("/api/groups/nope/advice").status_code for _ in range(6)]
        self.assertEqual(codes[:6], [400] * 6)
        self.assertEqual(codes[6:10], [404] * 4)
        self.assertEqual(codes[10:], [429] * 2)
        self.ai.assert_not_called()

    ADVICE = {"headline": "Most want Suzhou", "decisions": [{"key": "days", "option": 1, "pick": "Water town day",
                                                         "why": "Most votes", "compromise": ""}], "missed": ["Rain"]}

    def room(self, pid):
        return self.client.get(f"/api/groups/{pid}/room")

    def test_room_read_is_shared_made_once_and_never_sees_names_or_comments(self):
        self.m.ROOM.clear()
        pid = self.make_poll()["id"]
        self.assertEqual(self.room(pid).get_json(), {"advice": None, "count": 0})   # no votes: no AI call
        self.ai.reset_mock()
        self.ai.return_value = self.ADVICE
        self.client.post(f"/api/groups/{pid}/votes", json={"name": "Sam", "answers": {"days": 1, "comment": "secret plan"}})
        first = self.room(pid).get_json()
        self.assertEqual((first["advice"]["headline"], first["count"]), ("Most want Suzhou", 1))
        prompt = self.ai.call_args[0][0]
        self.assertNotIn("Sam", prompt)
        self.assertNotIn("secret plan", prompt)
        for _ in range(30):                                    # a whole class reading it: the saved copy
            self.assertEqual(self.room(pid).get_json(), first)
        self.client.post(f"/api/groups/{pid}/votes", json={"name": "Ana", "answers": {"days": 0}})
        self.room(pid)
        self.assertEqual(self.ai.call_count, 1)                # new vote, but less than a minute later: still saved
        self.m.ROOM[pid]["at"] -= 61
        self.assertEqual(self.room(pid).get_json()["count"], 2)
        self.assertEqual(self.ai.call_count, 2)                # a minute later and the count changed: one rewrite
        self.m.ROOM[pid]["at"] -= 61
        self.room(pid)
        self.assertEqual(self.ai.call_count, 2)                # same count: no rewrite

    def test_room_read_failure_keeps_the_last_good_read(self):
        self.m.ROOM.clear()
        pid = self.make_poll()["id"]
        self.ai.return_value = self.ADVICE
        self.client.post(f"/api/groups/{pid}/votes", json={"name": "Sam", "answers": {"days": 1}})
        self.room(pid)
        self.ai.side_effect = RuntimeError("AI down")
        self.client.post(f"/api/groups/{pid}/votes", json={"name": "Ana", "answers": {"days": 0}})
        self.m.ROOM[pid]["at"] -= 61
        res = self.room(pid)
        self.assertEqual(res.status_code, 200)
        self.assertEqual((res.get_json()["advice"]["headline"], res.get_json()["count"]), ("Most want Suzhou", 1))
        self.assertFalse(self.m.ROOM[pid]["busy"])

    def test_room_read_ai_calls_are_rate_limited_but_saved_reads_are_not(self):
        # Rule 8: rewrites share the AI budget (10/minute in tests; making the poll used 1). Reading the saved copy is free.
        self.m.ROOM.clear()
        pid = self.make_poll()["id"]
        self.ai.return_value = self.ADVICE
        codes = []
        for i in range(10):
            self.client.post(f"/api/groups/{pid}/votes", json={"name": f"P{i}", "answers": {"days": 1}})
            if pid in self.m.ROOM:
                self.m.ROOM[pid]["at"] -= 61
            codes.append(self.room(pid).status_code)
        self.assertEqual(codes, [200] * 9 + [429])
        self.assertEqual(self.ai.call_count, 1 + 9)
        self.m.ROOM[pid]["at"] = __import__("time").time()     # a fresh saved copy: 40 readers, no 429s
        self.assertEqual([self.room(pid).status_code for _ in range(40)], [200] * 40)

    def test_votes_have_their_own_roomier_limit(self):
        # A classroom shares one IP: 20 friends voting must not hit the AI or trip limits.
        poll = self.make_poll()
        codes = [self.client.post(f"/api/groups/{poll['id']}/votes", json={"name": f"P{i}"}).status_code for i in range(20)]
        self.assertEqual(codes, [201] * 20)

    def test_pages(self):
        poll = self.make_poll()
        self.assertEqual(self.client.get(f"/group/{poll['id']}").status_code, 200)
        self.assertEqual(self.client.get(f"/group/{poll['id']}/status").status_code, 200)
        self.assertEqual(self.client.get("/group/not-a-uuid").status_code, 404)


class ClassTripTest(FakeDbTest):
    """Publishing one trip + vote to everyone's Class trip tab. Same fake database as the group vote tests."""

    def setUp(self):
        super().setUp()
        from unittest import mock
        p = mock.patch.object(self.m, "PUBLISH_KEY", "class-pass")
        p.start()
        self.patches.append(p)

    def publish(self, poll, password="class-pass", planner_key=None):
        return self.client.post("/api/published", json={"poll_id": poll["id"]},
                                headers={"X-Publish-Key": password, "X-Planner-Key": planner_key or poll["key"]})

    def test_publishing_needs_the_password_and_your_own_vote(self):
        poll = self.make_poll()
        self.assertEqual(self.publish(poll, password="guess").status_code, 403)
        self.assertEqual(self.publish(poll, planner_key="not-mine").status_code, 404)
        self.assertEqual(self.tables["published_trips"], [])
        self.m.PUBLISH_KEY = ""
        self.assertEqual(self.publish(poll, password="").status_code, 503)   # no password set = publishing off

    def test_everyone_can_see_the_published_trip(self):
        self.assertEqual(self.client.get("/api/published").status_code, 404)
        self.assertEqual(self.client.get("/class-trip").status_code, 200)     # "nothing published yet"
        poll = self.make_poll()
        res = self.publish(poll)
        self.assertEqual(res.status_code, 201)
        key = res.get_json()["editor_key"]
        self.assertNotIn(key, str(self.tables["published_trips"]))         # only its hash is saved
        data = self.client.get("/api/published").get_json()
        self.assertEqual((data["poll_id"], data["decided"]["title"]), (poll["id"], "China"))
        page = self.client.get("/class-trip")
        self.assertEqual(page.status_code, 200)
        self.assertIn(poll["id"].encode(), page.data)

    def test_only_the_editor_key_updates_or_unpublishes(self):
        poll = self.make_poll()
        key = self.publish(poll).get_json()["editor_key"]
        new = {"decided": {"title": "China (updated)", "cities": [{"name": "Beijing"}]}}
        self.assertEqual(self.client.put("/api/published", json=new, headers={"X-Editor-Key": "guess"}).status_code, 404)
        self.assertEqual(self.client.put("/api/published", json=new, headers={"X-Editor-Key": key}).status_code, 200)
        self.assertEqual(self.client.get("/api/published").get_json()["decided"]["title"], "China (updated)")
        self.assertEqual(self.client.delete("/api/published", headers={"X-Editor-Key": "guess"}).status_code, 404)
        self.assertEqual(self.client.delete("/api/published", headers={"X-Editor-Key": key}).status_code, 200)
        self.assertEqual(self.client.get("/api/published").status_code, 404)

    def test_publishing_again_replaces_the_tab_and_the_old_key(self):
        first, second = self.make_poll(), self.make_poll()
        old = self.publish(first).get_json()["editor_key"]
        self.publish(second)
        self.assertEqual(len(self.tables["published_trips"]), 1)
        self.assertEqual(self.client.get("/api/published").get_json()["poll_id"], second["id"])
        self.assertEqual(self.client.delete("/api/published", headers={"X-Editor-Key": old}).status_code, 404)

    def test_password_guessing_is_slowed_down(self):
        poll = self.make_poll()
        codes = [self.publish(poll, password=f"guess{i}").status_code for i in range(6)]
        self.assertEqual(codes, [403] * 5 + [429])


class GroupTopicsTest(unittest.TestCase):
    """The planner ticks what the group helps with. Only those topics reach the AI, the deck and the results."""

    def test_topics_keep_deck_order_and_need_one(self):
        from app import clean_topics
        from werkzeug.exceptions import BadRequest
        self.assertEqual(clean_topics(["structure", "days", "evil"]), ["days", "structure"])
        for bad in [[], ["evil"], "days", None]:
            with self.assertRaises(BadRequest):
                clean_topics(bad)

    def test_prompt_only_asks_for_ticked_topics(self):
        from app import clean_decided, group_deck_prompt
        p = group_deck_prompt(clean_decided({"cities": [{"name": "Shanghai"}]}), "Shanghai", ["shopping", "structure"])
        self.assertIn('"shopping": whether to spend open time shopping', p)
        self.assertNotIn("hotel tiers", p)
        self.assertNotIn('"days": {', p)

    def test_deck_with_only_shopping(self):
        from app import build_deck, clean_decided
        deck = build_deck(GroupVoteHelpersTest.AI_DECK, clean_decided({"cities": [{"name": "Shanghai"}]}), "Shanghai", ["shopping"])
        self.assertEqual(deck["topics"], ["shopping"])
        self.assertNotIn("days", deck)
        self.assertNotIn("stay", deck)
        self.assertEqual(len(deck["shopping"]["options"]), 3)

    def test_results_for_the_ai_cover_only_ticked_topics(self):
        from app import build_deck, clean_decided, describe_results, summarize_votes
        deck = build_deck(GroupVoteHelpersTest.AI_DECK, clean_decided({"cities": [{"name": "Shanghai"}]}), "Shanghai", ["stay"])
        text = describe_results(deck, summarize_votes(deck, [{"name": "Sam", "answers": {"stay": 1}}]))
        self.assertIn("Where to stay: Nice hotel, far out 0, Good hotel, middle spot 1", text)
        self.assertNotIn("Shopping", text)
        self.assertNotIn("How planned", text)

    def test_route_rejects_no_topics_without_calling_the_ai(self):
        from unittest import mock
        import app as app_module
        app_module.limiter.reset()
        with mock.patch.object(app_module, "ask_ai") as ai:
            res = app_module.app.test_client().post("/api/groups", json={
                "focus": "Shanghai", "topics": [], "decided": {"cities": [{"name": "Shanghai"}]}})
            self.assertEqual(res.status_code, 400)
            ai.assert_not_called()
