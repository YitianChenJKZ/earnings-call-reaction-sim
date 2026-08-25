# Design notes

Research pass before any Vite code. Sites opened or closely read: [Linear](https://linear.app) (live, 2026-08-25), Stripe, Vercel, FT visual journalism, [The Pudding](https://pudding.cool), plus current Awwwards/Godly patterns (editorial type pairing, dark instrument UIs, scrollytelling wait states).

## Five techniques worth stealing

1. **Linear — the product *is* the hero.** The homepage is a working surface (issue list, command menu, diffs), not a marketing collage. Type is small, dense, and confident (~13px UI). For this app: the first screen should already be a stage, not a form with a lecture. One sentence of pitch, then the network.
2. **Stripe — one primary action, then silence.** Checkout and the marketing site both pick a single verb and starve competing CTAs. For this app: “Try the sample earnings call” is the only loud button. Upload is a secondary drop-target, not a second hero.
3. **Vercel — meta in monospace, chrome almost invisible.** Status, model, and timestamps are tabular and quiet so the artifact can be loud. For this app: temperature, cosine, and run IDs live in IBM Plex Mono; they never compete with the display serif on the company name.
4. **FT visual journalism — data colour is a legend, not decoration.** FT charts pick one chromatic scale and explain it. For this app: the cold→hot sentiment gradient is the only saturated colour. Node fill, the temperature dial, and the share card all use the same stops. No second accent.
5. **The Pudding — the wait is the story.** Scrollytelling turns loading into narrative beats. For this app: SSE is not a spinner. Nodes light as each persona finishes; the orbit filling in *is* the show. Motion: 180–220ms ease-out, no bounce, no spring circus.

## Three things that would be wrong here

1. **Linear’s issue-tracker density for a 20-second stranger.** A public visitor is not triaging a backlog. We steal Linear’s restraint, not its information density.
2. **Stripe/Vercel marketing gradients and grid-as-brand.** This is an earnings instrument. Soft purple-blue AI glows would read as a toy and kill shareability with the people who cover these stocks.
3. **Pudding-length essays on first load.** Depth is on tap (persona sheet). The first five seconds must make the point without a scroll of methodology.

## Design thesis

Treat the covering desk as a physical instrument: newsprint-dark field, one display serif for the company, tabular mono for the numbers, and a single heat scale for how the print landed. The company sits in the middle; analysts orbit; colour is sentiment and nothing else. Generation is a lighting sequence, not a progress bar. Every card is labelled as simulation so the realism can be the wow without being a lie. It should feel like a terminal from a serious paper, not a SaaS template — that contrast is what someone screenshots.
