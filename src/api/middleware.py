from fastapi import Request, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from collections import defaultdict
from time import time
import jwt
from src.utils.auth import decode_token

security = HTTPBearer()
_rate_store: dict = defaultdict(list)
RATE_LIMIT = 20
RATE_WINDOW = 60


def rate_limit_check(user_id: str):
    now = time()
    window = _rate_store[user_id]
    _rate_store[user_id] = [t for t in window if now - t < RATE_WINDOW]
    if len(_rate_store[user_id]) >= RATE_LIMIT:
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Max 20 requests/minute.")
    _rate_store[user_id].append(now)


def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    try:
        payload = decode_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

    user_id = payload.get("sub")
    rate_limit_check(user_id)
    return {"user_id": user_id, "role": payload.get("role")}


def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admin role required")
    return current_user
