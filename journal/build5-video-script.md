# Build 5 · 2-minute video script

**Before recording**
- Open https://nextstop-x4bo.onrender.com about 2 minutes early, because it can take 30–60s to wake up.
- Use a clean calendar: menu bar → **Start over**.
- Have these tabs ready: the live app, PostHog (a session replay from the unassisted tester), and the GitHub repo (`evals/scorecard.md` and a green Actions run).
- Record with QuickTime (File → New Screen Recording) or Loom. Upload it to YouTube as **Unlisted** and send me the link.
- The trip in the demo is a real one: from New York, ~10 days in mid-April, hiking and lakes, about $1,000.

---

## 1. The problem (0:00–0:25), shown on the Product Page

Show: the hand-drawn Guatemala workflow image in the PRD.

> "When I planned my Guatemala trip, I started with what I knew: ten free days, I wanted hiking, and it had to be cheap. Then I spent days across dozens of tabs comparing countries, dates and flights. And 'cheapest' isn't 'best': I once saved $200 on a flight that cost me five extra hours. AI planners skip all of that and hand you a finished trip you didn't really decide. Nextstop lets you make one decision at a time, with the trade-offs in front of you."

## 2. A complete run on the live app (0:25–1:35)

Show: the live URL in the address bar first.

1. **Empty calendar → Start planning your trip** (0:25)
   > "This is the live app. It starts with an empty calendar."
2. **What you know** (0:30): Leaving from *New York*, When *mid-April*, Length *~10 days*, Budget *$1,000*, Activities *hiking, lakes*. Leave Where blank.
   > "I enter what I already know. Rough is fine."
3. **Suggest what to decide first** (0:45): wait for the ranked list.
   > "The AI suggests what to decide first, and why. I still choose."
4. **Research this → Where** (0:55): type the factor *cheap to get to*, press Enter, and tick **Hard rule**. Click **Get AI options**.
   > "Each decision gets its own research page. I say what matters. 'Cheap to get to' is a dealbreaker."
5. **The options** (1:05): scroll one card slowly. Point at the cost breakdown and the **"!" watch-out** lines.
   > "Each option says why it fits me, what it costs, and what to watch out for: things I didn't know to ask, like holiday price spikes."
6. **Choose this → Lock it in** (1:20), then **← Back to calendar**.
   > "I pick one and lock it in. The calendar updates, and next-step.txt tells me what to research next."

If the AI is slow, cut the wait out while editing.

## 3. Evidence (1:35–2:00)

1. **PostHog** (1:35): play 5 seconds of the unassisted tester's replay.
   > "I sent the link to [who] with no instructions. PostHog recorded them planning [what] on their own."
2. **Eval scorecard** (1:45): `evals/scorecard.md` or the scorecard on the Product Page.
   > "I tested the AI's options on ten cases, including bad and adversarial input. It went from 32 to 39 out of 40, and a second grader from OpenAI agreed it improved."
3. **Checks + safety** (1:52): a green GitHub Actions run.
   > "Every change runs tests, a dependency audit and a secret scan before it can deploy. There's a $10 hard spending cap, and I can roll back in under two minutes. Thanks!"
