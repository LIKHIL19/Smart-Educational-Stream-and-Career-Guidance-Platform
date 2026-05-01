import html
import os
import sys

import streamlit as st

PROJECT_ROOT = os.path.abspath(os.path.dirname(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from auth import auth_page
from chat_manager import (
    append_assistant_message,
    append_user_message,
    ensure_chat_exists,
    get_current_chat,
    get_current_chat_id,
    init_chat_state,
    rename_chat,
    delete_chat,
)
from database import get_user
from home_page import render_home_page
from profile import profile_page
from settings_page import render_settings_page
from sidebar_components import render_sidebar
from ui_styles import apply_global_styles

APP_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if APP_ROOT not in sys.path:
    sys.path.insert(0, APP_ROOT)

from app.services.chat_service import ChatService


st.set_page_config(
    page_title="Career Guidance Assistant",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_global_styles()


@st.cache_resource
def get_chat_service():
    return ChatService()


def init_session() -> None:
    defaults = {
        "user": None,
        "current_page": "Home",
        "debug_mode": False,
        "show_delete_confirm_for": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

    init_chat_state()


def render_message_bubble(role: str, content: str) -> None:
    role_label = "You" if role == "user" else "Assistant"
    bubble_class = "chat-bubble-user" if role == "user" else "chat-bubble-assistant"
    safe_content = html.escape(content or "").replace("\n", "<br>")

    st.markdown(
        f"""
        <div class="{bubble_class}">
            <div class="chat-role">{role_label}</div>
            <div class="chat-content">{safe_content}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_chat_page() -> None:
    chat = get_current_chat()

    if not chat:
        st.session_state.current_page = "Home"
        st.rerun()
        return

    title = chat.get("title", "Conversation")
    created_at = chat.get("created_at", "")
    message_count = len(chat.get("messages", []))

    st.markdown(
        f"""
        <div class="chat-topbar">
            <div>
                <div class="chat-title-main">{html.escape(title)}</div>
                <div class="chat-title-sub">Created {html.escape(created_at)} · {message_count} messages</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    header_col1, header_col2, header_col3 = st.columns([3, 1.2, 1.2], gap="small")

    current_chat_id = get_current_chat_id()

    with header_col1:
        new_name = st.text_input(
            "Rename conversation",
            value=title,
            key=f"top_rename_{current_chat_id}",
        )

    with header_col2:
        if st.button("Save Title", use_container_width=True):
            rename_chat(current_chat_id, new_name)
            st.rerun()

    with header_col3:
        if st.button("Delete Chat", use_container_width=True):
            delete_chat(current_chat_id)
            st.rerun()

    st.markdown('<div class="chat-shell">', unsafe_allow_html=True)

    for idx, msg in enumerate(chat["messages"]):
        render_message_bubble(msg["role"], msg["content"])

        if msg["role"] == "assistant" and st.session_state.get("debug_mode", False):
            debug = msg.get("debug", {}) or {}
            with st.expander(f"Response Details {idx + 1}", expanded=False):
                st.write(f"Intent: {debug.get('intent', '')}")
                st.write(f"Route: {debug.get('route', '')}")
                st.write(f"In Domain: {debug.get('is_in_domain', '')}")

                warnings = debug.get("warnings", []) or []
                errors = debug.get("errors", []) or []

                if warnings:
                    st.write("Warnings:")
                    for w in warnings:
                        st.write(f"- {w}")

                if errors:
                    st.write("Errors:")
                    for e in errors:
                        st.write(f"- {e}")

                kg_context = debug.get("kg_context", "")
                rag_context = debug.get("rag_context", "")

                if kg_context:
                    st.text_area(f"KG Context {idx}", kg_context, height=160)
                if rag_context:
                    st.text_area(f"RAG Context {idx}", rag_context, height=220)

    st.markdown("</div>", unsafe_allow_html=True)

    prompt = st.chat_input("Ask your question")

    if prompt:
        chat_id = ensure_chat_exists()
        append_user_message(chat_id, prompt)

        with st.spinner("Generating response"):
            try:
                service = get_chat_service()
                result = service.handle_query(prompt)

                response_text = (result.get("response") or "").strip()
                if not response_text:
                    response_text = "I could not generate a response."

                append_assistant_message(chat_id, response_text, debug=result)

            except Exception as exc:
                error_text = f"Error: {str(exc)}"
                append_assistant_message(chat_id, error_text, debug={"errors": [error_text]})

        st.rerun()


def main() -> None:
    init_session()

    if not st.session_state.user:
        auth_page()
        return

    render_sidebar()

    user = get_user(st.session_state.user)

    if st.session_state.current_page == "Profile":
        profile_page()
    elif st.session_state.current_page == "Settings":
        render_settings_page()
    elif st.session_state.current_page == "Chat":
        render_chat_page()
    else:
        render_home_page(user=user)


if __name__ == "__main__":
    main()