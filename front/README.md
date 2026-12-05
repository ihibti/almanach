# Farmanach: the grower's page

React page for stream E (issue #7). It replays one day on the demo farm and shows the grower a dated irrigation decision with its probability, the agent's question, and the plan to approve.

```bash
cd front
npm install
npm run dev        # http://localhost:5173
```

No ClickHouse needed: the page reads `src/data/seed.json`, exported from `seed/*.jsonl`. After the seed changes:

```bash
python3 front/scripts/export_seed.py
```

## What is real and what is not

- **Real, from the seed:** the 20 maize parcels (RPG 2023), the 4 SIM2 cells and their soil constants, the Timestral 28M forecasts (21 quantiles, 14 leads, 38 cutoff dates), the SIM2 values shown as "what really happened".
- **Synthetic:** the reel (12 ha a day), as in the seed. The pixel map is schematic: every plot is drawn with an area proportional to its own and grouped by SIM2 cell ("secteur"), but shapes and positions are not the real ones. The layout is computed, so it follows whatever plots and cells the export contains.
- **Decision:** `src/lib/forecast.ts` is a port of `farmanach.core` (`quantiles.prob_below`, `round.farm_decision`, `decision.decide`, `decision.crossing_date_range`, `probe.volumetric_to_swi`). It reproduces the seed's table decisions on all 38 dates (action, probability, watering day of every plot).
- **Stand-in until stream D is wired:** when the grower types a probe reading, the page shifts that cell's quantiles by (reading − modelled SWI) and decides with no band, as `reading_sensitivity` does. The real path is `answer_ask`, which re-forecasts with Timestral. The page says so on screen. There is no trace link yet: `trace_id` is empty in the seed.

## The page

- **Header:** replayed date. 18 June 2025 (ask, chance 0.30) and 20 June 2025 (start, chance 0.50) are one click away; the other 36 dates are in the list.
- **Decision:** start, wait or ask, with the chance against the 0.16 cost-loss ratio and the ±0.15 band.
- **Mesure demandée:** the probe question for the hinge plot's cell, on a ruler that shows the reading that flips the decision.
- **Parcelles:** the 20 plots in the reel's order, with area, soil water today, expected crossing date, risk before the reel arrives and watering day.
- **Plan à valider:** the round by sector and day, approve or reject.
- **Prévisions sur 14 jours:** per sector, the 10–90 % range, the chance of being below the trigger, the reel's passes, and a toggle for what really happened.
- **Agent (LibreChat):** the "Demander à l’agent" button (or the `/` key) opens LibreChat in a small floating window, on Mistral Large 4. It can be dragged by its header, expanded into a full-height side panel (resizable from its left edge), and on a phone it is a bottom sheet that closes when pulled down. Before the first question the window shows ready-made questions; a question is typed in the field at the top of the window. Data from the page can be attached to it with "Partager des données de la page": one forecast day, the 14 days of a sector, a plot, the decision, the plan. Each question opens a new LibreChat conversation. The visible message is the question alone; the role, a short frame and the attached data travel as the conversation's instructions (LibreChat's `promptPrefix` URL parameter), so the grower never sees them. Once a conversation is open, follow-ups are typed in LibreChat's own field at the bottom; "Nouvelle question" reopens the top field for a fresh conversation, and "Copier" puts the attached data on the clipboard to paste into the conversation already open. With the `farmanach` MCP server ticked in LibreChat (see `front/librechat/README.md`), Mistral calls Farmanach's tools (ClickHouse) for anything not in the hidden instructions. Animations use Motion (`motion/react`, formerly Framer Motion) and follow the system's reduced-motion setting. Run LibreChat with `cd front/librechat && docker compose up -d` (see `front/librechat/README.md`), and set `VITE_LIBRECHAT_URL`, `VITE_LIBRECHAT_ENDPOINT=Mistral` and `VITE_LIBRECHAT_MODEL=mistral-large-4-0` in `front/.env`. The page has a dark theme (default) and a light one.

## Where to wire the agents

| File | Replace with |
|---|---|
| `src/data/farm.ts` (`runOf`) | `forecasts` and `sim2_daily` read from ClickHouse |
| `src/lib/forecast.ts` (`decide`) | rows of `decisions` for the run; `quantilesFor` with the forecast anchored by the ask |
| `src/components/Asks.tsx` (`onAnswer`) | `answer_ask` |
| `src/lib/librechat.ts` (`systemFor`, `attach*`) | the instructions and data sent to the agent; replace with an agent id (`VITE_LIBRECHAT_AGENT_ID`) once stream D's agents are reachable from LibreChat |
| `src/components/Outbox.tsx` (`onStatus`) | a re-inserted `outbox` row, and the Langfuse link from `trace_id` |

## Design

Colours, type (Figtree, 14 px base), spacing, radii and motion follow the Astryx Design System tokens (https://astryx.atmeta.com/, neutral theme), copied as CSS custom properties at the end of `src/styles.css`. Astryx's React components (`@astryxdesign/core`, StyleX) are not installed. The pixel map keeps its own palette.
