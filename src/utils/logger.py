import json
import datetime
from pathlib import Path
from src.utils.config import AUDIT_LOG_PATH


def log_query(entry: dict) -> None:
    entry["timestamp"] = datetime.datetime.utcnow().isoformat() + "Z"
    Path(AUDIT_LOG_PATH).parent.mkdir(parents=True, exist_ok=True)
    with open(AUDIT_LOG_PATH, "a") as f:
        f.write(json.dumps(entry) + "\n")
