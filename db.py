import json
import os
from datetime import date

DB_FILE = "users.json"


def load() -> dict:
    if not os.path.exists(DB_FILE):
        return {}
    try:
        with open(DB_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        return {int(k): v for k, v in raw.items()}
    except Exception:
        return {}


def save(users: dict):
    try:
        with open(DB_FILE, "w", encoding="utf-8") as f:
            json.dump({str(k): v for k, v in users.items()}, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[DB] Ошибка сохранения: {e}")


def default_user() -> dict:
    return {
        "premium": False,
        "uses": 0,
        "last_reset": str(date.today()),
        "invited": 0,
        "settings": {"len": 5, "sym": "both", "style": "random"}
    }
