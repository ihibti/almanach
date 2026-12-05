# LibreChat online (Hugging Face Space)

Puts a LibreChat instance online for the page's "Agent" panel, with Mistral as its only endpoint.
Nothing here contains a secret: keys are typed into the Space's settings.

## What is in this folder

| File | Role |
|---|---|
| `librechat.yaml` | Declares the Mistral endpoint. The Space reads it from GitHub through `CONFIG_PATH`, so a push to `main` updates the instance at its next restart. |
| `Dockerfile` | The official template's Dockerfile plus `CONFIG_PATH`. |
| `env.additions` | The variables to set, for a self-hosted LibreChat. |

## Steps (about 15 minutes, all in a browser)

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

## Known limit

The page and the Space are two different sites. Browsers may refuse LibreChat's login cookie inside the side panel (third-party cookie rules). If the panel keeps asking to log in, use "Ouvrir dans un onglet": the question and the on-screen data are carried over in the link.

Sources: https://www.librechat.ai/docs/remote/huggingface , https://www.librechat.ai/docs/configuration/dotenv (`CONFIG_PATH`), https://www.librechat.ai/docs/configuration/librechat_yaml/ai_endpoints/mistral
