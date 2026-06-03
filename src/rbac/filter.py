from src.rbac.engine import RBACContext


def filter_chunks(chunks: list, rbac_ctx: RBACContext) -> tuple:
    allowed = []
    blocked = 0

    for chunk in chunks:
        chunk_roles_raw = chunk.get("metadata", {}).get("allowed_roles", "all")
        chunk_clearance = int(chunk.get("metadata", {}).get("clearance_level", 1))
        chunk_roles = [r.strip() for r in chunk_roles_raw.split(",")]

        role_ok = (
            rbac_ctx.user.role in chunk_roles
            or "all" in chunk_roles
            or rbac_ctx.user.role == "admin"
        )
        clearance_ok = rbac_ctx.clearance_level >= chunk_clearance

        if role_ok and clearance_ok:
            allowed.append(chunk)
        else:
            blocked += 1

    return allowed, blocked
