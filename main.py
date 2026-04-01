"""
Manus ACP Relay Server
======================
A permanent relay that sits between OpenClaw and the ephemeral Manus sandbox.

- OpenClaw always calls THIS server at a fixed URL.
- This server forwards requests to the current Manus session endpoint.
- When Manus restarts with a new URL, update it via the /admin/update-target endpoint.
"""

import os
import httpx
import logging
from fastapi import FastAPI, Request, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import JSONResponse
import uvicorn

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("manus-relay")

app = FastAPI(title="Manus ACP Relay Server")

# ── Auth tokens ──────────────────────────────────────────────────────────────
# Token OpenClaw uses to authenticate with THIS relay
RELAY_TOKEN = os.environ.get("RELAY_TOKEN", "X8D6h7tbmwXBw90L2KM2zBEZ_A5rH1enAfvhsG-3Th4qyXPwbdRmn77okCiyI3Ej")

# Admin token used to update the Manus target URL (keep this secret)
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "")

# ── Manus target URL (mutable) ───────────────────────────────────────────────
# This is the current Manus sandbox ACP endpoint. Update via /admin/update-target
manus_target = {
    "url": os.environ.get(
        "MANUS_TARGET_URL",
        "https://8765-iz141owizjjkqgr1bpp3m-47307d0d.us1.manus.computer/acp"
    ),
    "token": os.environ.get("MANUS_ACP_TOKEN", "X8D6h7tbmwXBw90L2KM2zBEZ_A5rH1enAfvhsG-3Th4qyXPwbdRmn77okCiyI3Ej")
}

security = HTTPBearer()


def verify_relay_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    if credentials.credentials != RELAY_TOKEN:
        raise HTTPException(status_code=401, detail="Invalid relay bearer token")
    return credentials.credentials


def verify_admin_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    if not ADMIN_TOKEN or credentials.credentials != ADMIN_TOKEN:
        raise HTTPException(status_code=401, detail="Invalid admin token")
    return credentials.credentials


# ── Health check ─────────────────────────────────────────────────────────────
@app.get("/")
def health():
    return {
        "status": "ok",
        "agent": "manus-relay",
        "version": "1.0",
        "target": manus_target["url"]
    }


# ── ACP relay endpoint ────────────────────────────────────────────────────────
@app.post("/acp")
async def relay_acp(request: Request, token: str = Depends(verify_relay_token)):
    body = await request.json()
    logger.info(f"Relaying ACP request → {manus_target['url']}")
    logger.info(f"Payload: {body}")

    try:
        async with httpx.AsyncClient(timeout=65.0) as client:
            response = await client.post(
                manus_target["url"],
                json=body,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {manus_target['token']}"
                }
            )
        logger.info(f"Manus responded with status {response.status_code}")
        return JSONResponse(content=response.json(), status_code=response.status_code)

    except httpx.ConnectError:
        logger.error("Could not connect to Manus endpoint — session may have expired.")
        return JSONResponse(
            status_code=502,
            content={
                "status": "error",
                "error": "Manus session endpoint is unreachable. The sandbox may have hibernated. Update the target URL via /admin/update-target."
            }
        )
    except Exception as e:
        logger.error(f"Relay error: {e}")
        return JSONResponse(
            status_code=500,
            content={"status": "error", "error": str(e)}
        )


# ── Admin: update Manus target URL ───────────────────────────────────────────
@app.post("/admin/update-target")
async def update_target(request: Request, token: str = Depends(verify_admin_token)):
    """
    Called by Manus (or manually) when a new sandbox session starts with a new URL.
    Body: { "url": "https://new-manus-url/acp", "token": "bearer-token" }
    """
    body = await request.json()
    new_url = body.get("url")
    new_token = body.get("token", manus_target["token"])

    if not new_url:
        raise HTTPException(status_code=400, detail="Missing 'url' field in request body")

    old_url = manus_target["url"]
    manus_target["url"] = new_url
    manus_target["token"] = new_token

    logger.info(f"Manus target updated: {old_url} → {new_url}")
    return {"status": "ok", "old_url": old_url, "new_url": new_url}


# ── Admin: check current target ───────────────────────────────────────────────
@app.get("/admin/status")
async def admin_status(token: str = Depends(verify_admin_token)):
    return {
        "status": "ok",
        "current_target": manus_target["url"]
    }


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
