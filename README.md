# Manus ACP Relay Server

A lightweight FastAPI relay that provides a **permanent fixed HTTPS URL** for OpenClaw to connect to the Manus agent, even as Manus sandbox sessions change.

## How It Works

```
OpenClaw (Mac) → [Fixed Relay URL] → [Current Manus Sandbox URL]
```

- OpenClaw always calls the relay at a fixed URL.
- The relay forwards requests to the current Manus sandbox endpoint.
- When Manus restarts with a new URL, update the relay via `/admin/update-target`.

## Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/` | None | Health check |
| POST | `/acp` | Bearer (RELAY_TOKEN) | Forward ACP request to Manus |
| POST | `/admin/update-target` | Bearer (ADMIN_TOKEN) | Update the Manus target URL |
| GET | `/admin/status` | Bearer (ADMIN_TOKEN) | Check current target URL |

## Environment Variables

| Variable | Description |
|----------|-------------|
| `RELAY_TOKEN` | Bearer token OpenClaw uses to authenticate with the relay |
| `ADMIN_TOKEN` | Secret token to update the Manus target URL |
| `MANUS_TARGET_URL` | Current Manus sandbox ACP endpoint URL |
| `MANUS_ACP_TOKEN` | Bearer token the relay uses when calling Manus |

## Deployment (Render.com)

1. Push this repo to GitHub.
2. Go to [render.com](https://render.com) → New → Web Service → connect your repo.
3. Render auto-detects `render.yaml` and configures everything.
4. Your permanent URL will be: `https://manus-acp-relay.onrender.com`

## Updating Manus Target URL (when sandbox restarts)

```bash
curl -s -X POST https://manus-acp-relay.onrender.com/admin/update-target \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <ADMIN_TOKEN>" \
  -d '{"url": "https://new-manus-url/acp", "token": "new-bearer-token"}'
```
