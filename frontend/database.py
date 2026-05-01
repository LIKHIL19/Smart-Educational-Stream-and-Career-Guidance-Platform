import json
import os
from typing import Any, Dict, Optional


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "users.json")


def load_users() -> Dict[str, Any]:
    if not os.path.exists(DB_FILE):
        return {}

    try:
        with open(DB_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
            return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def save_users(users: Dict[str, Any]) -> None:
    safe_users = users if isinstance(users, dict) else {}

    with open(DB_FILE, "w", encoding="utf-8") as file:
        json.dump(safe_users, file, indent=4, ensure_ascii=False)


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def get_user(email: str) -> Optional[Dict[str, Any]]:
    users = load_users()
    return users.get(normalize_email(email))


def add_user(email: str, data: Dict[str, Any]) -> None:
    users = load_users()
    users[normalize_email(email)] = data
    save_users(users)


def update_user(email: str, data: Dict[str, Any]) -> None:
    users = load_users()
    users[normalize_email(email)] = data
    save_users(users)