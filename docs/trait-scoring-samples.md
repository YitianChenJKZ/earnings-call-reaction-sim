# Trait scoring audit samples

Each real analyst question is scored on two axes by the extraction model:
`focus_class` — mechanical (margins, guidance, opex, buybacks, unit economics)
vs strategic (competition, roadmap, market structure, long-term vision) — and
`edge_score` 0-10 (0-3 accepts management framing, 4-6 probes neutrally,
7-10 presses on contradictions, competitors, or past-guidance misses).
The rows below are deterministic audit samples spread evenly across the edge range.

| question id | question (truncated) | focus_class | edge | rationale |
|---|---|---|---|---|
| nvda-2025-08-27-morgan-stanley-moore-3 | Great, thank you. Congratulations on reopening the China opportunity. Can you talk about the long-term prospe… | strategic | 3 | Congratulatory framing with neutral long-term China opportunity and licensing questions |
| nvda-2024-05-22-morgan-stanley-moore-3 | Great. Thank you. Understanding what you just said about how strong demand is, you have a lot of demand for H… | strategic | 5 | Neutral probe on product-transition demand and potential Hopper pause |
| nvda-2024-11-20-morgan-stanley-moore-4 | Great. Thank you. I wonder if you could talk a little bit about what you're seeing in the inference market. Y… | strategic | 5 | Neutral probe of inference growth, workload mix, and aging Hopper deployment implications |
| nvda-2025-11-19-goldman-sachs-schneider-3 | Afternoon. Thanks for taking my question. In the past, you've talked about roughly 40% of your shipments tied… | strategic | 5 | Neutral probe of future inference mix, product positioning, TAM, and customer applications |
| tsla-2025-01-29-new-street-ferragu-2 | Hey, thanks guys for taking the question. So, I have a question, Elon, on deploying like robotaxis in June in… | strategic | 5 | Neutral probe on robotaxi deployment, unsupervised driving roadmap, user access, and expected timing |
| nvda-2024-11-20-cantor-fitzgerald-muse-0 | Yeah. Good afternoon. Thank you for taking the question. I guess just a question for you on the debate around… | strategic | 6 | Probes scaling concerns and links customer challenges to incremental Blackwell demand |
| nvda-2025-11-19-ubs-arcuri-4 | Thanks a lot. Jensen, many of your customers are pursuing behind the meter power, but like what's the single … | strategic | 6 | Neutral probe into growth constraints across power, financing, memory, and foundry capacity |
| nvda-2024-08-28-bank-of-america-arya-0 | Thanks for taking my question. Jensen, you mentioned in the prepared comments that there's a change in the Bl… | mechanical | 7 | Probes Blackwell timing, revenue impact, and whether design issues undermine stated shipment expectations |
| tsla-2025-07-23-morgan-stanley-jonas-1 | Great. Hello, everybody. So, Elon, as Tesla, Inc. moves into this next phase of physical AI, autonomous human… | strategic | 7 | Challenges governance and control over strategically sensitive technologies, despite flattering and reassuring framing |
| tsla-2025-04-22-new-street-ferragu-0 | Hey, guys. Can you hear me? That's great. I'm super excited to hear about robotaxi and Optimus becoming a ver… | strategic | 8 | Challenges Tesla’s claimed product superiority by probing underpenetration, competitor preferences, and strategies to ad |

Total questions scored: 96. Model: gpt-5.6-luna.
