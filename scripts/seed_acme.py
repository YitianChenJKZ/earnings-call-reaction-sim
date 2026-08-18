#!/usr/bin/env python3
"""Write bundled ACME transcripts (raw + JSON) and persona cards.

Content is fictional: Acme Automation, industrial robotics. Names of
analysts/firms are stock characters, not real coverage of a live ticker.
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from core.schemas import PersonaCard, QATurn, Transcript  # noqa: E402
from core.storage import save_persona, save_transcript, slugify_persona  # noqa: E402
import config  # noqa: E402

ANALYSTS = [
    ("Sarah Chen", "Goldman Sachs"),
    ("Marcus Webb", "Morgan Stanley"),
    ("Priya Nair", "JPMorgan"),
    ("David Okonkwo", "Bank of America"),
    ("Elena Rossi", "Barclays"),
    ("James Whitfield", "Citi"),
    ("Mei Lin", "UBS"),
    ("Thomas Brennan", "Wells Fargo"),
]


def A(name: str) -> tuple[str, str]:
    for n, f in ANALYSTS:
        if n == name:
            return n, f
    raise KeyError(name)


def turn(name: str, q: str, a: str) -> QATurn:
    n, f = A(name)
    return QATurn(analyst_name=n, firm=f, question=q, mgmt_answer=a)


# --- remarks -----------------------------------------------------------------

R_Q2_25 = """Good afternoon. I'm Jane Holt, CEO of Acme Automation, joined by Robert Hale, our CFO.

Q2 was a trough quarter, and we will not dress it up. Revenue was $412 million, down 6% year over year. Adjusted operating margin compressed 180 basis points to 14.2%, almost entirely mix and under-absorption at the Suzhou plant. We shipped the last of the channel inventory that built up in China through 2024; destocking is done. Book-to-bill was 1.04, the first print above 1 since Q3 2024.

The more important number is the first production order from a US hyperscaler for our pallet-cell line, $18 million, shipping in Q4. It is not yet a run-rate business. It is a proof point that warehouse robotics can sit next to our core discrete-manufacturing franchise.

Software and services were 17% of revenue. Attach on new cells held at 41%. We are not raising the 2025 attach target of 45%.

Robert will walk the bridge. We are holding full-year revenue guidance of $1.72 to $1.78 billion and adjusted op margin of 15.5% to 16.0%. Capex stays at $95 million; we will not pre-build for a data-center cycle we have not won.

Questions after Robert.
"""

R_Q3_25 = """Thank you for joining Acme's third quarter call.

Revenue was $438 million, up 3% year over year and ahead of the high end of the range we gave in August. Operating margin recovered 70 basis points sequentially to 14.9%. China sequential growth turned positive for the first time in five quarters. The hyperscaler pallet-cell order is on track; a second hyperscaler is in paid pilot.

Software attach on new cells was 46%, beating the 45% full-year target a quarter early. Recurring software ARR is $71 million, up 28% year over year. That is the number I want you to remember. Hardware still pays the bills; software is what changes the multiple.

We are raising the low end of revenue guidance to $1.74 billion and lifting adjusted op margin to 15.8%–16.2%. We are not raising the high end. Lead times on servo drives remain stretched, and we will not bake a second hyperscaler conversion into the year.

Tariff commentary: the 301 list still does not cover our finished cells. About 12% of COGS is China-origin components that would be in scope if the list expands. We have dual-sourced 60% of that bill of materials; the rest lands in 1H26.
"""

R_Q4_25 = """I'll keep prepared remarks short; the letter is posted.

Q4 revenue $481 million. Full-year $1.769 billion, at the top of the original range and inside the raised range. Full-year adjusted op margin 16.0% on the nose. Free cash flow $214 million.

The hyperscaler cell shipped. A second production award, $41 million over 2026, was signed in January — after the quarter close, so it is not in Q4 bookings. Book-to-bill for Q4 was 1.11. Backlog $620 million, 1.4 turns.

2026 guidance: revenue $1.92 to $2.02 billion, adjusted op margin 16.4% to 17.0%. That guide assumes no new 301 coverage on finished cells, one hyperscaler ramping, the second starting in Q3, and China flattish. Mix helps: software ARR expected $92 to $98 million.

We are adding $20 million of capex versus the prior frame for a US cell-assembly line in Ohio, qualifying for 45X. That line is insurance against tariff expansion, not a demand signal.

Competitive note: we lost two automotive cell bids to a Japanese incumbent on price. We will not chase that work. Automotive is 18% of revenue and shrinking by design.
"""

R_Q1_26 = """Q1 revenue $467 million, up 9% year over year. Adjusted op margin 16.3%, 40 basis points above the implied guide. Book-to-bill 1.08.

The Ohio line poured foundations. Dual-source of the remaining China-origin COGS is at 81%, ahead of plan. Pricing in China remains promotional; we gave 80 basis points of price there and still grew units. Global ASP was up 1.4% as software mix more than offset China.

Hyperscaler one is billing. Hyperscaler two delayed the Q3 start to Q4 on their warehouse software freeze, not on our hardware. We are not changing 2026 revenue guidance. We are narrowing op margin to 16.5%–17.0%, taking the low end up, because Q1 conversion was better than we modeled.

Inventory days fell to 78 from 91 a year ago. That is the cleanest balance sheet we have had since 2022. We announced a $150 million buyback authorization; we have not bought a share yet and will not while the Ohio line is a cash use.

I want to be direct about competition. The Japanese incumbent is now quoting pallet cells in the US. They are 12 to 18 months behind on software. We will compete on integration, not on the robot arm.
"""

R_Q2_26 = """Q2 revenue $512 million, up 24% year over year. Adjusted operating margin 16.8%. Book-to-bill 1.21, the highest since 2021. Backlog $748 million.

The print is a mix story. Discrete manufacturing grew 7%. Logistics and warehouse, which was rounding error two years ago, was 19% of revenue this quarter. Hyperscaler one ran at a $90 million annualized rate. Hyperscaler two's PO arrived in June, so Q4 start is intact. A third hyperscaler — European — entered a paid design-in.

Software ARR $86 million, already inside the 2026 ARR guide with two quarters left. Attach on new cells 54%. We are raising 2026 revenue to $2.05–$2.12 billion and adjusted op margin to 16.8%–17.3%. Capex is now $130 million, $15 million above January, for long-lead tooling on the Ohio line.

What I will not do is extrapolate 24% growth. Automotive is still shrinking. China units were up, price still down. Tariff risk is unchanged: finished cells still off the 301 list; we plan as if that can change in a week.

Robert: cash conversion was 108% of adjusted net income. Buyback: we executed $22 million in the quarter at an average of $41. We have $128 million remaining on the authorization.
"""


# --- Q&A per call ------------------------------------------------------------

def qa_q2_25() -> list[QATurn]:
    return [
        turn("Sarah Chen", "The 180 bps of margin compression — how much is Suzhou under-absorption versus mix versus price, and when does Suzhou absorb again?",
             "About 110 bps absorption, 50 mix, 20 price. Suzhou needs another 8–10 points of utilization, which we expect by Q4 if China destock is truly done."),
        turn("Marcus Webb", "The $18 million hyperscaler order — is that a one-off cell or the start of a framework, and how should we think about 2026 contribution if they don't repeat?",
             "It is a production order, not a framework. If they don't repeat, 2026 logistics is still a small number. We are not putting a run-rate in the guide."),
        turn("Priya Nair", "You held capex at $95 million. With a hyperscaler proof point, why not pull forward capacity, and how are you thinking about buybacks versus that optionality?",
             "We will not pre-build. FCF goes to the balance sheet this year. Buybacks wait until we are through the destock hangover."),
        turn("David Okonkwo", "How much of the China destock was real end-demand versus channel, and what is your residual China exposure if a tariff list expansion hits finished cells?",
             "Channel is flushed. China is 22% of revenue. Finished cells are not on 301 today. If they go on, we have no US assembly qualified — that is a 2026 problem, not a 2025 one."),
        turn("Elena Rossi", "Attach held at 41% and you didn't raise the 45% target. What is blocking attach — sales compensation, product gaps, or customer willingness?",
             "Compensation and a reporting module customers still don't love. Product gap more than willingness. We ship the module in Q4."),
        turn("James Whitfield", "Book-to-bill 1.04 — how much of that bookings print is the hyperscaler versus core restock, and where are inventory days going in the second half?",
             "Hyperscaler is most of the incremental bookings. Inventory days should grind from 94 toward 85 by year-end if destock holds."),
        turn("Mei Lin", "If logistics stays a proof point and auto stays weak, why shouldn't the multiple compress from here given the margin trough?",
             "Because ARR is compounding and destock is over. We don't manage the multiple. We manage attach and absorption."),
        turn("Thomas Brennan", "Utilization at Suzhou and the US plants — what utilization do you need to hold the 15.5% margin floor, and is overtime still in the model?",
             "Mid-70s utilization holds the floor. Overtime is out of the model as of June. US plants are already there; Suzhou is not."),
    ]


def qa_q3_25() -> list[QATurn]:
    return [
        turn("Sarah Chen", "You beat on margin by 70 bps sequential. How much of that is Suzhou absorption versus mix from software, and is 16% still the right exit rate?",
             "Split is roughly 40 absorption, 30 mix. Exit rate into the low 16s is reasonable if attach holds. Not promising it."),
        turn("Marcus Webb", "Second hyperscaler in paid pilot — what is the conversion hurdle, and if it converts in Q1, how much of 2026 revenue is it?",
             "Hurdle is their warehouse software stack, not our cell. If it converts, think tens of millions, not hundreds. We did not put it in the 2025 raise."),
        turn("Priya Nair", "You raised the low end but not the high end. What would have to be true to raise the high end — is it servo lead times or conversion risk?",
             "Servo lead times first. Conversion second. We will not raise a high end we cannot source."),
        turn("David Okonkwo", "12% of COGS in-scope if 301 expands — you dual-sourced 60%. What does the residual 40% do to margin if tariffs hit tomorrow, and is Mexico a real alternative?",
             "Unmitigated it is 80 to 100 bps. Mexico is a packing option, not a cell line. Ohio is the real alternative and it is not built."),
        turn("Elena Rossi", "ARR $71 million, up 28%, attach 46%. How much of ARR is actually recurring versus first-year license, and what is net retention?",
             "About 80% is true subscription. Net retention 118%. First-year licenses are shrinking as a mix of ARR."),
        turn("James Whitfield", "Lead times on servo drives — how many weeks, and are you over-ordering into inventory to protect Q4?",
             "18 to 22 weeks. We are not over-ordering. That is why the high end didn't move."),
        turn("Mei Lin", "Software is 'what changes the multiple' — at 17–20% of revenue, what ARR scale do you think the market needs to underwrite a software multiple on the whole company?",
             "I don't know the market's number. Internally we care about $100 million ARR with 120% retention. We are not there."),
        turn("Thomas Brennan", "Services mix and field utilization — are you hiring technicians ahead of the hyperscaler installs, and what does that do to 4Q margin?",
             "We hired 30 field techs. It costs about 20 bps in Q4. We will take that."),
    ]


def qa_q4_25() -> list[QATurn]:
    return [
        turn("Sarah Chen", "You lost two auto bids on price. How much more auto revenue is at risk in 2026, and does walking away from that work actually help mix enough to hold the 16.4% margin low end?",
             "Auto is 18% going toward low-teens. Walking away helps mix 30–40 bps, which is inside the guide. We will not match the Japanese price."),
        turn("Marcus Webb", "The $41 million second award is post-quarter. Why should we treat 2026 logistics as a run-rate rather than two discrete POs, and what is implied hyperscaler revenue in the $1.92–$2.02 billion guide?",
             "Implied logistics is roughly $140–$170 million. It is still discrete POs. Run-rate language is yours, not ours."),
        turn("Priya Nair", "Ohio capex +$20 million and 45X — what is the payback if tariffs never expand, and why is this better than returning that cash via buyback given you just printed $214 million of FCF?",
             "If tariffs never expand, payback is long — five-plus years. It is insurance. Buybacks are not off the table in 2026; they are not in the January plan."),
        turn("David Okonkwo", "Guidance assumes no new 301 coverage. What is the sensitivity if finished cells go on the list in Q2, and can Ohio be online fast enough to matter in 2026?",
             "Ohio does not save 2026. A 2026 list expansion is a margin and a delay problem. Sensitivity is 100–150 bps if we eat it, less if we surcharge."),
        turn("Elena Rossi", "ARR guide $92–$98 million. Attach has to keep rising from 46% — what is the 2026 attach assumption, and where does attach saturate?",
             "Attach assumption is ~50%. Saturation is probably high-50s on new cells. Installed-base conversion is slower."),
        turn("James Whitfield", "Backlog $620 million, 1.4 turns. How much of that backlog is auto that you might still wish you didn't have, and what is cancellation risk?",
             "Auto is under 15% of backlog. Cancellation risk is low; these are production cells with deposits."),
        turn("Mei Lin", "Op margin 16.4–17.0% with mix help. If hyperscaler two slips, do you still hold 16.4, or is that the first number to go?",
             "16.4 holds without hyperscaler two. The high end does not."),
        turn("Thomas Brennan", "You said automotive shrinking by design. What happens to the services book attached to those auto lines — do you keep the annuity or does it walk with the hardware?",
             "Most of the auto services book stays. It is a high-retention annuity. Hardware going away does not zero the service."),
    ]


def qa_q1_26() -> list[QATurn]:
    return [
        turn("Sarah Chen", "Global ASP up 1.4% while China price was down 80 bps — can you bridge how much of the ASP is software mix versus US price, and is China promotional pricing now structural?",
             "Software mix is most of the plus 1.4. US price is slightly positive. China promo is competitive, not structural forever, but it is 2026's problem."),
        turn("Marcus Webb", "Hyperscaler two slipped from Q3 to Q4 on their software freeze. Why isn't that a cut to the $1.92–$2.02 billion guide, and what is the slippage risk into 2027?",
             "The PO isn't cancelled. Guide already assumed a Q3 start toward the high end. Base case didn't need Q3 billing. 2027 risk exists if their freeze extends; we don't see that."),
        turn("Priya Nair", "You authorized $150 million and bought nothing. What is the hurdle to actually execute — Ohio cash use, valuation, or window — and how should we model FCF uses for the year?",
             "Ohio is the cash use in 1H. We will be in the market in 2H if the line is on budget. Don't model the full $150 million this year."),
        turn("David Okonkwo", "Dual-source at 81% — what does the last 19% look like, and if a 301 expansion hits before Ohio is qualified, do you surcharge or eat it?",
             "Last 19% is two servo SKUs and a controller ASIC. We surcharge first, eat only what we can't pass through. Ohio qualification is Q4."),
        turn("Elena Rossi", "You narrowed margin to 16.5–17.0%. How much of that is Q1 conversion repeating versus a one-time absorption gift, and is 54% attach still the path?",
             "Q1 conversion had some one-time absorption. Underlying is closer to 16.5. Attach in Q1 was 49%; 54% is a Q2–Q4 path, not a print."),
        turn("James Whitfield", "Inventory days 78, cleanest since 2022. Are you now under-inventoried for a logistics surge, and what do lead times look like on the long-pole parts?",
             "We are not under-inventoried for the guide. A third hyperscaler converting this year would strain servos. Lead times 16–20 weeks, better than last year."),
        turn("Mei Lin", "The Japanese incumbent quoting pallet cells in the US — on a like-for-like cell, what is the price gap, and how much of your win-rate in logistics is software versus incumbent lethargy?",
             "Price gap is 8–12% in their favor. Win-rate is software and integration. Lethargy helps. We do not assume they stay slow."),
        turn("Thomas Brennan", "Ohio foundations are poured — what is the staffing plan, and will 2H margin absorb a dual-running US/Suzhou footprint before Suzhou can shrink?",
             "Staffing is 180 people by year-end. Dual-running costs ~30 bps in 2H. Suzhou doesn't shrink this year; China demand is still real."),
    ]


def qa_q2_26() -> list[QATurn]:
    return [
        turn("Sarah Chen", "Logistics at 19% of revenue and margin up 50 bps sequential — how much of the 16.8% is mix from warehouse versus core operational improvement, and is 17.3% the right high end if mix mean-reverts?",
             "About 30 bps mix, 20 operational. If mix mean-reverts, the high end comes down, the low end of the new range still holds on operations."),
        turn("Marcus Webb", "You raised revenue to $2.05–$2.12 billion after a 1.21 book-to-bill. How much of that raise is hyperscaler two's June PO versus broad-based bookings, and what is implied 2H growth?",
             "Most of the raise is the June PO plus a healthier core. Implied 2H growth is high-teens, not 24. Do not annualize Q2."),
        turn("Priya Nair", "Capex to $130 million and a $22 million buyback in the same quarter — how do we reconcile 'Ohio first' with buying stock, and what is the remaining authorization cadence?",
             "Ohio is still first; $22 million does not crowd it out. Cadence is opportunistic. Remaining $128 million is not a 2026 commitment."),
        turn("David Okonkwo", "Tariff risk unchanged, finished cells still off-list. With logistics now a real US-shipped mix, does a 301 expansion hit a bigger dollar of revenue than it would have a year ago?",
             "Yes. More US-destined cells. Dollar sensitivity is larger; percent-of-revenue is larger too. Ohio is the hedge and it is not producing yet."),
        turn("Elena Rossi", "ARR $86 million already inside the $92–$98 million guide. Are you sandbagging ARR, and what is attach saturation now that you printed 54%?",
             "Not sandbagging — conversions slip. We will update ARR if Q3 holds. 54% is new-cell attach, not installed base. Saturation still high-50s."),
        turn("James Whitfield", "Backlog $748 million. How much is concentrated in the three hyperscalers, and what happens to turns if one of them pushes out a warehouse?",
             "Hyperscalers are about a third of backlog. A push-out drops turns, not the year, unless it is a cancel. Deposits sit in that backlog."),
        turn("Mei Lin", "24% growth, raised guide, and you still say do not extrapolate. What is the mid-cycle growth rate this company should underwrite once logistics is a vertical rather than a surprise?",
             "Mid-cycle is high-single, low-double digit. Logistics can live in that. 24% is a mix shift year, not a mid-cycle."),
        turn("Thomas Brennan", "Cash conversion 108%. With Ohio tooling and field hiring for a European design-in, does conversion stay above 100% in 2H or do we finally see the working-capital use?",
             "2H conversion comes down toward 80–90 as Ohio tools land. Full-year still above 90. European design-in is people, not inventory."),
    ]


def qa_q3_26() -> list[QATurn]:
    return [
        turn("Sarah Chen", "Ohio is now shipping. How much of the 70 bps sequential margin is US absorption versus logistics mix, and what is the 4Q exit if mix cools?",
             "About 40 bps Ohio absorption, 30 mix. If mix cools we still exit in the high 16s. We will not guide 17.5 on a three-quarter mix run."),
        turn("Marcus Webb", "Hyperscaler three converted. Is the European design-in now a 2027 number, and how much of the raise is that conversion versus core discrete?",
             "Most of the raise is hyperscaler three plus Ohio throughput. The European design-in is still 2027. Core discrete is mid-single digit."),
        turn("Priya Nair", "Buyback $71 million year-to-date against $130 million capex. What is the 2027 capital frame now that Ohio is online — is the insurance capex done?",
             "Ohio is in the run-rate. 2027 capex drops toward $90–$100 million unless we add a second US line. Buyback remains opportunistic, not a formula."),
        turn("David Okonkwo", "Finished cells still off the 301 list, Ohio now producing. If the list expands tomorrow, what share of US-destined volume can Ohio cover in 2027 versus still being imported?",
             "Ohio covers roughly 40% of US-destined cells in 2027 at current bookings. The rest still moves from Suzhou. A list expansion is a surcharge on the uncovered 60%."),
        turn("Elena Rossi", "ARR $101 million, ahead of the old $92–$98 million guide. Is attach saturating at 56%, and what is installed-base conversion now that you have three hyperscalers live?",
             "New-cell attach 56%. Installed-base conversion is 11% trailing. Hyperscalers attach higher; the installed discrete base is slower. We will not print 60% attach as a target."),
        turn("James Whitfield", "Inventory days 74 with Ohio filling. Are you double-stocking the dual footprint, and what are servo lead times now that three hyperscalers are pulling?",
             "Some dual-footprint buffer, maybe 4 days. Servo lead times 14–18 weeks. We are not going to 60 days to chase a fourth conversion we have not won."),
        turn("Mei Lin", "You finally printed $100 million ARR. Does that re-rate the stock in your internal model, or is mid-cycle still high-single-digit growth with a hardware multiple?",
             "Internally we still underwrite high-single, low-double digit. $100 million ARR with 120% retention is the software conversation. We have the ARR; retention is 119%. Close, not done."),
        turn("Thomas Brennan", "Ohio utilization versus Suzhou — can Suzhou shrink in 2027, and what does the dual-running cost look like as a 2027 margin headwind?",
             "Suzhou does not shrink in 2027; China units are still growing. Dual-running is a 20 bps 2027 headwind, not 30. Field hiring for hyperscaler three is the bigger 4Q cost."),
    ]


R_Q3_26 = """Q3 revenue $548 million, up 25% year over year. Adjusted operating margin 17.1%. Book-to-bill 1.14. Backlog $810 million.

Ohio shipped its first production cells in August. Utilization there is 41% and rising. That is why margin moved 30 basis points more than mix alone would have given us. Hyperscaler three — the European design-in we mentioned in Q2 — converted to a production PO in September, $38 million into 2027.

Software ARR $101 million. Attach on new cells 56%. We are raising 2026 revenue to $2.14–$2.20 billion and adjusted op margin to 17.0%–17.4%. Full-year ARR $108–$114 million.

I will say this once: 25% is still a mix-shift year. Discrete manufacturing grew 6%. Auto declined. China price is still promotional. The 301 list is unchanged. Ohio is the hedge that is now a factory, not a slide.

Robert: cash conversion 91% as Ohio tools hit. Buyback $49 million in the quarter, $71 million year-to-date. Remaining authorization $79 million.
"""


CALLS = [
    ("2025-07-30", "Q2 2025", R_Q2_25, qa_q2_25),
    ("2025-10-29", "Q3 2025", R_Q3_25, qa_q3_25),
    ("2026-01-28", "Q4 2025", R_Q4_25, qa_q4_25),
    ("2026-04-29", "Q1 2026", R_Q1_26, qa_q1_26),
    ("2026-07-29", "Q2 2026", R_Q2_26, qa_q2_26),
    ("2026-10-28", "Q3 2026", R_Q3_26, qa_q3_26),
]


PERSONAS = [
    PersonaCard(
        name="Sarah Chen",
        firm="Goldman Sachs",
        coverage_focus="gross margin bridge, mix vs. absorption",
        question_style="Opens with a numeric bridge; follows up if management rounds.",
        recurring_concerns=["margin bridge quality", "China price vs. mix", "whether logistics mix is sustainable"],
        example_questions=[
            "The 180 bps of margin compression — how much is Suzhou under-absorption versus mix versus price, and when does Suzhou absorb again?",
            "Global ASP up 1.4% while China price was down 80 bps — can you bridge how much of the ASP is software mix versus US price?",
        ],
        last_seen=date(2026, 10, 28),
    ),
    PersonaCard(
        name="Marcus Webb",
        firm="Morgan Stanley",
        coverage_focus="bookings quality, hyperscaler run-rate vs. one-off POs",
        question_style="Tests whether a print is a run-rate or a discrete award; hostile to extrapolation.",
        recurring_concerns=["hyperscaler conversion", "guide vs. bookings", "second-order slippage"],
        example_questions=[
            "The $18 million hyperscaler order — is that a one-off cell or the start of a framework?",
            "Why isn't the Q3-to-Q4 slip a cut to the revenue guide?",
        ],
        last_seen=date(2026, 10, 28),
    ),
    PersonaCard(
        name="Priya Nair",
        firm="JPMorgan",
        coverage_focus="capital allocation, buybacks vs. tariff-insurance capex",
        question_style="Always ties FCF uses to an alternative; wants a hurdle rate.",
        recurring_concerns=["Ohio payback if tariffs never come", "buyback authorization vs. execution", "capex creep"],
        example_questions=[
            "Why not pull forward capacity, and how are you thinking about buybacks versus that optionality?",
            "How do we reconcile Ohio-first with buying stock in the same quarter?",
        ],
        last_seen=date(2026, 10, 28),
    ),
    PersonaCard(
        name="David Okonkwo",
        firm="Bank of America",
        coverage_focus="China, 301 tariffs, dual-source and Ohio hedge",
        question_style="Geopolitical and COGS-first; asks for residual unhedged percent.",
        recurring_concerns=["301 list expansion on finished cells", "unhedged China-origin COGS", "surcharge vs. eat"],
        example_questions=[
            "What is your residual China exposure if a tariff list expansion hits finished cells?",
            "If a 301 expansion hits before Ohio is qualified, do you surcharge or eat it?",
        ],
        last_seen=date(2026, 10, 28),
    ),
    PersonaCard(
        name="Elena Rossi",
        firm="Barclays",
        coverage_focus="software attach, ARR quality, net retention",
        question_style="Will not accept 'software' as a slogan; separates subscription from license.",
        recurring_concerns=["true recurring mix of ARR", "attach saturation", "installed-base conversion"],
        example_questions=[
            "How much of ARR is actually recurring versus first-year license, and what is net retention?",
            "Are you sandbagging ARR now that $86 million is inside the guide?",
        ],
        last_seen=date(2026, 10, 28),
    ),
    PersonaCard(
        name="James Whitfield",
        firm="Citi",
        coverage_focus="inventory days, lead times, backlog concentration",
        question_style="Supply-chain accountant; wants weeks, days, and cancel risk.",
        recurring_concerns=["servo lead times", "whether inventory is too lean for a surge", "hyperscaler backlog concentration"],
        example_questions=[
            "Are you over-ordering into inventory to protect Q4?",
            "Are you now under-inventoried for a logistics surge?",
        ],
        last_seen=date(2026, 10, 28),
    ),
    PersonaCard(
        name="Mei Lin",
        firm="UBS",
        coverage_focus="mid-cycle growth, multiple, what scale of ARR re-rates the stock",
        question_style="Valuation-aware; asks management to underwrite a mid-cycle number.",
        recurring_concerns=["do not annualize mix-shift years", "ARR scale for a software multiple", "competitive price gaps"],
        example_questions=[
            "What ARR scale do you think the market needs to underwrite a software multiple?",
            "What is the mid-cycle growth rate once logistics is a vertical rather than a surprise?",
        ],
        last_seen=date(2026, 10, 28),
    ),
    PersonaCard(
        name="Thomas Brennan",
        firm="Wells Fargo",
        coverage_focus="plant utilization, field staffing, services annuity",
        question_style="Operations and people; follows the dual-running cost of new plants.",
        recurring_concerns=["Suzhou vs. Ohio utilization", "field-tech hiring into margin", "auto services book durability"],
        example_questions=[
            "What utilization do you need to hold the margin floor?",
            "Will 2H margin absorb a dual-running US/Suzhou footprint?",
        ],
        last_seen=date(2026, 10, 28),
    ),
]


def to_raw(t: Transcript) -> str:
    lines = [
        f"Acme Automation ({t.ticker}) {t.quarter} Earnings Call",
        t.call_date.isoformat(),
        "",
        "Operator: Welcome to Acme Automation's earnings conference call.",
        "",
        "Prepared Remarks",
        "",
        t.prepared_remarks.strip(),
        "",
        "Question-and-Answer Session",
        "",
    ]
    for q in t.qa:
        lines += [
            f"Q: {q.analyst_name}, {q.firm}",
            q.question.strip(),
            "",
            "A: Jane Holt",
            q.mgmt_answer.strip(),
            "",
        ]
    return "\n".join(lines)


def main() -> None:
    raw_root = config.DATA_DIR / "raw" / "ACME"
    raw_root.mkdir(parents=True, exist_ok=True)
    for day, quarter, remarks, qa_fn in CALLS:
        t = Transcript(
            ticker="ACME",
            call_date=date.fromisoformat(day),
            quarter=quarter,
            prepared_remarks=remarks.strip(),
            qa=qa_fn(),
            source="manual-paste",
            source_url=None,
        )
        path = save_transcript(t)
        raw_path = raw_root / f"{day}.txt"
        raw_path.write_text(to_raw(t), encoding="utf-8")
        print(f"transcript {path}  raw {raw_path}  qa={len(t.qa)}")
    for card in PERSONAS:
        card.slug = slugify_persona(card.firm, card.name)
        card.ticker = "ACME"
        path = save_persona("ACME", card)
        print(f"persona   {path}")
    print(f"\nDone. {len(CALLS)} transcripts, {len(PERSONAS)} personas.")


if __name__ == "__main__":
    main()
