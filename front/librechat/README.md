# LibreChat for the Agent panel

Two ways to run LibreChat with Mistral as its only endpoint: Docker on this machine, or a Hugging Face Space online.
Nothing here contains a secret: keys are typed into the Space's settings.

## On this machine, with Docker

```bash
cd front/librechat
docker compose up -d        # LibreChat on http://localhost:3080, with its own MongoDB
docker compose logs -f librechat
docker compose down         # stop (data is kept in Docker volumes)
```

`docker-compose.yml` runs two containers: LibreChat and MongoDB. It mounts `librechat.yaml` and already allows the page (ports 5173 and 5179) to show LibreChat in its side panel.
It reads `front/librechat/.env`, which is ignored by git and must hold `MISTRAL_API_KEY`, `CREDS_KEY` (64 hex characters), `CREDS_IV` (32), `JWT_SECRET` and `JWT_REFRESH_SECRET` (`openssl rand -hex 32`).
First visit: register an account on http://localhost:3080, then set `ALLOW_REGISTRATION` to `"false"` in the compose file if the machine is shared.

## What is in this folder

| File | Role |
|---|---|
| `librechat.yaml` | Declares the Mistral endpoint. The Space reads it from GitHub through `CONFIG_PATH`, so a push to `main` updates the instance at its next restart. |
| `Dockerfile` | The official template's Dockerfile plus `CONFIG_PATH`. |
| `docker-compose.yml` | LibreChat and MongoDB on this machine. |
| `env.additions` | The variables to set, for a LibreChat installed another way. |

## Online, on a Hugging Face Space (about 15 minutes, all in a browser)

1. **Database.** Create a free cluster on MongoDB Atlas, allow access from anywhere (`0.0.0.0/0`), copy the connection string.
2. **Space.** On huggingface.co: New Space, SDK "Docker", blank template, public. Upload this folder's `Dockerfile` as the Space's `Dockerfile`, and add `app_port: 3080` to the front matter of the Space's `README.md`.
3. **Secrets** (Space settings, "Variables and secrets", as secrets):
   - `MONGO_URI`: the Atlas connection string
   - `MISTRAL_API_KEY`: the same key as in `almanach/.env`
   - `CREDS_KEY`, `CREDS_IV`, `JWT_SECRET`, `JWT_REFRESH_SECRET`: from https://www.librechat.ai/toolkit/creds_generator
4. **Variables** (same screen, as variables):
   - `ALLOW_REGISTRATION=true` (set it back to `false` once your account exists)
   - `CSP_ENABLED=true`, `CSP_REPORT_ONLY=false`, `X_FRAME_OPTIONS=off`
   - `CSP_FRAME_ANCESTORS='self' http://localhost:5173 http://localhost:5179` plus the page's public address if it has one
5. Wait for the build, open the Space's address (`https://<user>-<space>.hf.space`), register an account, pick "Mistral".
6. In `front/.env`: `VITE_LIBRECHAT_URL=https://<user>-<space>.hf.space`, then restart `npm run dev`.

## Agent tools (MCP)

`librechat.yaml` declares the `farmanach` MCP server, served by the Farmanach API at `/mcp/` (`uv run uvicorn farmanach.api:app --port 8000`, from the repository root). Nine tools read the farm, forecasts, decision, probe-reading effect, national map, backtest, asks and work orders from ClickHouse; `decide_work_order` writes and refuses unless the grower confirmed in the chat.

To use them from the page's chat panel: open LibreChat once, click the **Farmanach** MCP badge under the message field (or the plug menu) and tick `farmanach`. LibreChat keeps that choice for every new chat (`localStorage.LAST_MCP_new`), including the ones the page opens, so the hidden instructions (date, attached data) and the tools work together. The page's instructions tell the model which `cutoff` and `farm_id` to pass.

## Known limit

The page and the Space are two different sites. Browsers may refuse LibreChat's login cookie inside the side panel (third-party cookie rules). If the panel keeps asking to log in, use "Ouvrir dans un onglet": the question and the on-screen data are carried over in the link.

Sources: https://www.librechat.ai/docs/remote/huggingface , https://www.librechat.ai/docs/configuration/dotenv (`CONFIG_PATH`), https://www.librechat.ai/docs/configuration/librechat_yaml/ai_endpoints/mistral
