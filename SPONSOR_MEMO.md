# Sponsor Memo: Nextstop

Caroline Paul · Dec 14, 2026 · [Live app](https://nextstop-x4bo.onrender.com) · [Product Page](https://building-with-ai-f26.github.io/cp4449-project1/)

## Decision: continue through December, then kill in January

I'm continuing Nextstop for one more month, over winter break, as a personal project. I'm not continuing it as a startup. In January I'll stop building. The live site and Product Page stay up as a portfolio piece, since they cost $0 to host and the AI spend has a hard cap.

So this memo is half "continue" (what December realistically takes and costs) and half "kill" (why I'm not taking it further, honestly).

## Why I'm continuing for a month

Not because it will make money. I'm continuing for four reasons.

- **I'm the user.** I take about 5 ski trips a year, plus several weekend trips, and I did 2 solo trips this year and want more. Group and solo planning is a big part of my life, and I'm the one who usually does it. I'm not sure Nextstop is useful to anyone else, but it's my own planning process written down as software.
- **I love building the UI.** I was always interested in UI/UX and creative coding but never coded outside of work. Building a UI with AI is a new kind of process: prompt, iterate, notice what I like and don't like, repeat. The UX is also a big part of the product. Seeing the whole trip on one calendar and walking through decisions step by step is the point, versus a pile of tabs. People buy into a product when they can see how to use it and what it does. A good UI on a weaker product sells; a bad UI on a good product reaches only part of its market.
- **It's a creative outlet.** Business school is about revenue and profit. My job in tech was about runtime, memory and efficiency. This is something I'd use myself and can pour creativity into, and it costs almost nothing.
- **It helps in interviews, especially for FDE and SWE roles.** Every product podcast I listen to says the same thing: to stand out, use the latest models and build things. It doesn't need to be grand. In coffee chats people ask what I'm building, how I use Claude Code, and what I've deployed, put in front of users, and changed based on how they used it. An agent makes each step fast now, but that loop (ship, watch, change) is what product and SWE people do every day, and forward-deployed engineers most of all.

## What it does that "Claude, plan my trip" doesn't

I don't trust an AI that says "this is the best flight." I want every reasonable option laid out with clear pros and cons, and then I go the last mile and decide. Nextstop is built around that:

- **One decision at a time.** Where, when, how long, budget, transport, stays, activities. I lock each one, and later suggestions respect it.
- **Trade-offs, not answers.** 2–4 options per decision, each with why it fits my stated factors, a cost breakdown, and a "watch out for" (a holiday that spikes prices, a tight connection).
- **The whole trip on one calendar**, with travel between stops and a running budget, instead of a long chat I have to scroll.
- **Group decisions.** Friends vote on a stop and the planner watches results live. That's my ski-trip problem.

## What I realistically need: AI only for judgment, code and data for facts

The main lesson from my evals: the AI is good at judgment and bad at facts. In the first run it planned 2027 trips with the 2026 calendar. Even after the fix it still misses one-day holidays at the edge of a date range (Japan, Feb 11). It also wrote option totals that didn't match their own cost lines. Prompt changes didn't fix the facts. Moving them into code did: the server now adds up totals itself, and 0 of 27 are off.

So for December, every job gets the cheapest tool that does it reliably:

| Job | Done by | Why |
| --- | --- | --- |
| Weigh options against my factors, explain trade-offs, write "watch out for" warnings | AI (Claude Sonnet 5.5) | Real judgment. Evals: 38/40 from Claude, 29/40 from an OpenAI grader |
| Suggest what to decide next | AI | Judgment, short output |
| Add up costs and budgets | Code (already done) | The AI got 6 of 27 totals wrong; code gets 0 wrong |
| Holidays and weekdays | A holiday-data library or API, not the AI | Two prompt fixes failed. Facts belong in data |
| Current flight prices and times | A flight-data API call | A search is a lookup, not reasoning |
| Grade the flights it finds against my factors | AI, once, on the API results | This is where the AI adds value |

The flight check I want to add is a **pipeline, not an agent**: code calls one flight API, and the AI makes one call to grade the results. An agent that decides what to search and loops over tool calls would cost 3–5 times more per check and be harder to test, and it gains nothing here. It also must use official APIs, not scraping. When I tested an agent browsing Airbnb and Vrbo, it worked, but their terms forbid bots.

## Costs: under $10 in cash for December, about $0.20–0.55 per planned trip

Total spend so far is $3.02 on OpenRouter (as of Dec 7, across every build) and $0 on hosting.

### Fixed costs (what I pay no matter how many people use it)

| Item | December cost | Notes |
| --- | --- | --- |
| Claude subscription (Claude Code) | $20 / month (Claude Pro) | I'd pay this anyway. It's the main tool for building |
| Hosting (Render web service) | $0 | Free tier. Sleeps after ~15 min idle, so the first visit takes 30–60 s. Paid tier (~$7/mo) only if a Substack post sends traffic |
| Database (Supabase, dev + prod) | $0 | Free tier. Free projects pause after about a week with no use |
| Analytics (PostHog), CI (GitHub Actions) | $0 | Free tiers |
| Domain | $0 | Skipping it. The onrender.com link works, and a .com is ~$12/yr if I ever want one |
| OpenRouter AI budget | Hard $10 lifetime cap | Pay per use. AI calls stop at the cap |

### Variable costs (per user and per task)

I price Claude Sonnet 5.5 because it's what passed my evals ($2 per million input tokens, $10 per million output). I haven't tested a cheaper model. Re-running the same 10-case eval on a cheaper model costs about $0.10, so that's the cheap way to find out.

| Task | Cost | How I got it |
| --- | --- | --- |
| AI options for one decision | ~$0.015 | Measured: 770 input + 1,375 output tokens |
| One full decision (options + next step) | ~$0.02–0.05 | Options measured; the rest estimated |
| Flight check as a pipeline (1–3 API searches + one AI grading call) | ~$0.02–0.07 | Estimate: ~3,000 input + ~1,200 output tokens to grade ~20 flights (~$0.02), plus $0–0.015 per search depending on the API |
| Flight check as an agent (4–6 tool-calling steps) | ~$0.10–0.25 | Estimate: every step re-sends the growing context. The reason I'm not building it this way |
| A whole trip (~7 decisions + 2–3 flight checks) | **~$0.20–0.55** | Sum of the above |

**If a Substack post brings users:** 100 readers who each plan one trip would cost about $20–55 in AI, plus maybe $7 for a month of hosting that doesn't sleep. That's more than the $10 cap, so raising the cap would be a deliberate choice. The worst case is also bounded: each visitor gets at most 60 AI calls an hour (about $0.90), and the cap stops everything at $10.

Flight API prices here are approximate, from memory, and I'll check them before building.

## Expertise and meetings: one travel agent and one FDE, both optional

For a one-month personal project I don't need much. Two conversations would help, and one test group:

- **A travel agent (domain expertise, 30 minutes).** I'd like to see how a professional compares itineraries and which risks they check that I don't. That would make the "watch out for" warnings better. It would also test my one guess at a paying customer ("maybeee travel agents"). I expect they already have better tools, and I'd like to know for sure.
- **A forward-deployed engineer or AI PM (the meeting I'd ask you for).** Twenty minutes to walk through Nextstop the way an interviewer would: what they'd ask, what's impressive, what's missing. That's the real goal of the project, so it's the most useful meeting.
- **My ski group (users, not experts).** The group vote was built for this. I'll run it on a real trip this winter. That's the unassisted outside test I never got during the builds.

## Why I'm killing it in January

Honestly: it isn't a business, and I don't want it to be one. I don't see how it makes money. Travel AI is crowded (Mindtrip, Layla, Wanderlog, ChatGPT itself), and my edge is an approach and a UI, which is easy to copy. It isn't a technical dead end. The AI is good enough at judgment, and the facts can come from real data. I'm just not interested enough to put more time or any real money into it, and in January my time goes back to school and recruiting.

What I'll do in December, then stop:

1. Merge the three finished PRs (#24–#26) that finish moving the old page into the calendar.
2. Add real holiday data, which fixes the one eval case that still fails.
3. Build the flight check as a pipeline, and re-run the evals before shipping it.
4. Run a group vote with my ski group on a real trip.
5. Write about it on the Substack I'm starting about my career and travel.

What "kill" means in practice: no new features after December. The site stays up for interviews because it costs $0, and the $10 AI cap limits any risk. I'll back up the trips and let the free database pause. If the Substack post brings real users, I'll decide then whether to raise the cap. I won't keep building just in case.
