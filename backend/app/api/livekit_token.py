"""Issue a LiveKit access token for a new support call.

The browser calls POST /api/call, gets a fresh room (one room per call) and a
token that only lets it join that room. The voice worker joins every new room
automatically.
"""

import os
import uuid

from fastapi import APIRouter, HTTPException
from livekit import api

router = APIRouter()


@router.post("/api/call")
def start_call() -> dict[str, str]:
    url = os.getenv("LIVEKIT_URL")
    key = os.getenv("LIVEKIT_API_KEY")
    secret = os.getenv("LIVEKIT_API_SECRET")
    if not (url and key and secret):
        raise HTTPException(503, "LiveKit is not configured on the server.")

    room = f"call-{uuid.uuid4().hex[:12]}"
    identity = f"caller-{uuid.uuid4().hex[:8]}"
    token = (
        api.AccessToken(key, secret)
        .with_identity(identity)
        .with_name("Caller")
        .with_grants(api.VideoGrants(room_join=True, room=room))
        .to_jwt()
    )
    return {"url": url, "room": room, "token": token}
