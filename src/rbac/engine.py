import json
from dataclasses import dataclass, field
from pathlib import Path
from src.utils.config import USERS_PATH, ACCESS_POLICIES_PATH


@dataclass
class UserContext:
    user_id: str
    name: str
    role: str
    dept: str
    clearance: int


@dataclass
class RBACContext:
    user: UserContext
    allowed_collections: list
    clearance_level: int


def resolve_permissions(user_id: str) -> RBACContext:
    users = json.loads(Path(USERS_PATH).read_text())
    policies = json.loads(Path(ACCESS_POLICIES_PATH).read_text())

    user_data = users.get(user_id)
    if not user_data:
        raise ValueError(f"User {user_id} not found")

    user = UserContext(
        user_id=user_id,
        name=user_data["name"],
        role=user_data["role"],
        dept=user_data["dept"],
        clearance=user_data["clearance"],
    )

    role_map = policies["role_collection_map"]
    allowed = role_map.get(user.role, [])

    return RBACContext(
        user=user,
        allowed_collections=allowed,
        clearance_level=user.clearance,
    )
