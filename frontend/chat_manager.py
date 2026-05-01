from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

import streamlit as st


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def init_chat_state() -> None:
    defaults = {
        "chats": {},
        "current_chat_id": None,
        "show_delete_confirm_for": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def auto_title_from_prompt(prompt: str) -> str:
    prompt = " ".join((prompt or "").strip().split())
    if not prompt:
        return "New Conversation"

    short = prompt[:44].strip()
    return short + ("..." if len(prompt) > 44 else "")


def create_new_chat(title: str = "New Conversation") -> str:
    init_chat_state()

    chat_id = str(uuid.uuid4())
    st.session_state.chats[chat_id] = {
        "title": title,
        "created_at": _now_str(),
        "updated_at": _now_str(),
        "messages": [],
    }
    st.session_state.current_chat_id = chat_id
    st.session_state.current_page = "Chat"
    return chat_id


def get_chat(chat_id: str) -> Optional[Dict[str, Any]]:
    init_chat_state()
    return st.session_state.chats.get(chat_id)


def get_current_chat() -> Optional[Dict[str, Any]]:
    init_chat_state()
    chat_id = st.session_state.current_chat_id
    if not chat_id:
        return None
    return st.session_state.chats.get(chat_id)


def get_current_chat_id() -> Optional[str]:
    init_chat_state()
    return st.session_state.current_chat_id


def set_current_chat(chat_id: str) -> None:
    init_chat_state()
    if chat_id in st.session_state.chats:
        st.session_state.current_chat_id = chat_id
        st.session_state.current_page = "Chat"


def ensure_chat_exists() -> str:
    init_chat_state()

    if st.session_state.current_chat_id and st.session_state.current_chat_id in st.session_state.chats:
        return st.session_state.current_chat_id

    if st.session_state.chats:
        first_id = list(st.session_state.chats.keys())[-1]
        st.session_state.current_chat_id = first_id
        return first_id

    return create_new_chat()


def rename_chat(chat_id: str, new_title: str) -> bool:
    init_chat_state()

    if chat_id not in st.session_state.chats:
        return False

    cleaned = " ".join((new_title or "").strip().split())
    if not cleaned:
        return False

    st.session_state.chats[chat_id]["title"] = cleaned[:70]
    st.session_state.chats[chat_id]["updated_at"] = _now_str()
    return True


def delete_chat(chat_id: str) -> bool:
    init_chat_state()

    if chat_id not in st.session_state.chats:
        return False

    del st.session_state.chats[chat_id]

    if st.session_state.current_chat_id == chat_id:
        remaining_ids = list(st.session_state.chats.keys())
        if remaining_ids:
            st.session_state.current_chat_id = remaining_ids[-1]
            st.session_state.current_page = "Chat"
        else:
            st.session_state.current_chat_id = None
            st.session_state.current_page = "Home"

    if st.session_state.show_delete_confirm_for == chat_id:
        st.session_state.show_delete_confirm_for = None

    rename_key = f"rename_open_{chat_id}"
    if rename_key in st.session_state:
        del st.session_state[rename_key]

    return True


def clear_all_chats() -> None:
    init_chat_state()
    st.session_state.chats = {}
    st.session_state.current_chat_id = None
    st.session_state.current_page = "Home"
    st.session_state.show_delete_confirm_for = None


def append_user_message(chat_id: str, content: str) -> bool:
    init_chat_state()

    if chat_id not in st.session_state.chats:
        return False

    chat = st.session_state.chats[chat_id]
    content = (content or "").strip()
    if not content:
        return False

    chat["messages"].append(
        {
            "role": "user",
            "content": content,
        }
    )

    if chat["title"] == "New Conversation":
        chat["title"] = auto_title_from_prompt(content)

    chat["updated_at"] = _now_str()
    return True


def append_assistant_message(chat_id: str, content: str, debug: Optional[Dict[str, Any]] = None) -> bool:
    init_chat_state()

    if chat_id not in st.session_state.chats:
        return False

    chat = st.session_state.chats[chat_id]
    chat["messages"].append(
        {
            "role": "assistant",
            "content": (content or "").strip(),
            "debug": debug or {},
        }
    )
    chat["updated_at"] = _now_str()
    return True


def get_all_chats_sorted() -> List[tuple[str, Dict[str, Any]]]:
    init_chat_state()

    items = list(st.session_state.chats.items())
    items.sort(
        key=lambda item: item[1].get("updated_at", item[1].get("created_at", "")),
        reverse=True,
    )
    return items


def get_recent_chats(limit: int = 5) -> List[tuple[str, Dict[str, Any]]]:
    return get_all_chats_sorted()[:limit]


def get_total_messages() -> int:
    init_chat_state()
    return sum(len(chat.get("messages", [])) for chat in st.session_state.chats.values())