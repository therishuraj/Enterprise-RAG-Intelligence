import jwt
import datetime
import json
from typing import Optional
from pathlib import Path
from src.utils.config import JWT_SECRET, JWT_ALGORITHM, JWT_EXPIRY_SECONDS, USERS_PATH


def load_users() -> dict:
    return json.loads(Path(USERS_PATH).read_text())


def create_token(user_id: str, role: str) -> str:
    payload = {
        "sub": user_id,
        "role": role,
        "iat": datetime.datetime.utcnow(),
        "exp": datetime.datetime.utcnow() + datetime.timedelta(seconds=JWT_EXPIRY_SECONDS),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])


def authenticate_user(user_id: str, password: str) -> Optional[dict]:
    users = load_users()
    user = users.get(user_id)
    if user and user.get("password") == password:
        return {"user_id": user_id, **user}
    return None
