import csv
import json
from pathlib import Path


def parse_txt(filepath: str) -> str:
    return Path(filepath).read_text(encoding="utf-8")


def parse_csv(filepath: str) -> str:
    rows = []
    with open(filepath, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        for row in reader:
            rows.append(",".join(row))
    return "\n".join(rows)


def parse_json_logs(filepath: str) -> list:
    data = json.loads(Path(filepath).read_text(encoding="utf-8"))
    if isinstance(data, list):
        return [json.dumps(entry) for entry in data]
    return [json.dumps(data)]


def detect_and_parse(filepath: str) -> tuple:
    path = Path(filepath)
    ext = path.suffix.lower()
    if ext == ".txt":
        return parse_txt(filepath), "txt"
    elif ext == ".csv":
        return parse_csv(filepath), "csv"
    elif ext == ".json":
        entries = parse_json_logs(filepath)
        return "\n".join(entries), "json"
    else:
        return Path(filepath).read_text(encoding="utf-8", errors="ignore"), "txt"
