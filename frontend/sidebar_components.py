from __future__ import annotations

import html

import streamlit as st

from chat_manager import (
    clear_all_chats,
    create_new_chat,
    delete_chat,
    get_all_chats_sorted,
    rename_chat,
    set_current_chat,
)
from ui_styles import render_sidebar_brand


def render_sidebar() -> None:
    render_sidebar_brand()

    st.sidebar.markdown('<div class="sidebar-block-label">Workspace</div>', unsafe_allow_html=True)

    if st.sidebar.button("New Chat", use_container_width=True):
        create_new_chat()
        st.rerun()

    nav_col1, nav_col2 = st.sidebar.columns(2)
    with nav_col1:
        if st.button("Home", key="sidebar_home", use_container_width=True):
            st.session_state.current_page = "Home"
            st.rerun()

    with nav_col2:
        if st.button("Chat", key="sidebar_chat", use_container_width=True):
            if st.session_state.get("current_chat_id"):
                st.session_state.current_page = "Chat"
            else:
                st.session_state.current_page = "Home"
            st.rerun()

    nav_col3, nav_col4 = st.sidebar.columns(2)
    with nav_col3:
        if st.button("Profile", key="sidebar_profile", use_container_width=True):
            st.session_state.current_page = "Profile"
            st.rerun()

    with nav_col4:
        if st.button("Settings", key="sidebar_settings", use_container_width=True):
            st.session_state.current_page = "Settings"
            st.rerun()

    st.sidebar.markdown('<div class="sidebar-block-label">Preferences</div>', unsafe_allow_html=True)

    current_debug = st.session_state.get("debug_mode", False)

    sidebar_debug_value = st.sidebar.checkbox(
        "Show Debug Details",
        value=current_debug,
        key="sidebar_debug_mode",
    )

    if sidebar_debug_value != current_debug:
        st.session_state["debug_mode"] = sidebar_debug_value
        st.rerun()

    st.sidebar.markdown('<div class="sidebar-block-label">Chats</div>', unsafe_allow_html=True)

    chats = get_all_chats_sorted()
    if not chats:
        st.sidebar.markdown(
            """
            <div class="sidebar-empty-state">
                No chats yet.<br>Create a new conversation to get started.
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        for chat_id, chat_data in chats:
            title = chat_data.get("title", "Untitled")
            created_at = chat_data.get("created_at", "")
            is_active = chat_id == st.session_state.get("current_chat_id")

            item_class = "chat-item-active" if is_active else "chat-item"
            action_text = "Active" if is_active else "Open"

            st.sidebar.markdown(
                f"""
                <div class="{item_class}">
                    <div class="chat-item-title">{html.escape(title)}</div>
                    <div class="chat-item-meta">{html.escape(created_at)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            c1, c2, c3 = st.sidebar.columns([1, 1, 1])

            with c1:
                if st.button(action_text, key=f"sidebar_open_{chat_id}", use_container_width=True):
                    set_current_chat(chat_id)
                    st.rerun()

            with c2:
                if st.button("Rename", key=f"sidebar_rename_toggle_{chat_id}", use_container_width=True):
                    st.session_state[f"rename_open_{chat_id}"] = not st.session_state.get(
                        f"rename_open_{chat_id}", False
                    )
                    st.rerun()

            with c3:
                if st.button("Delete", key=f"sidebar_delete_toggle_{chat_id}", use_container_width=True):
                    st.session_state.show_delete_confirm_for = chat_id
                    st.rerun()

            if st.session_state.get(f"rename_open_{chat_id}", False):
                new_title = st.sidebar.text_input(
                    "New title",
                    value=title,
                    key=f"sidebar_rename_input_{chat_id}",
                    label_visibility="collapsed",
                )

                rc1, rc2 = st.sidebar.columns(2)
                with rc1:
                    if st.button("Save", key=f"sidebar_rename_save_{chat_id}", use_container_width=True):
                        rename_chat(chat_id, new_title)
                        st.session_state[f"rename_open_{chat_id}"] = False
                        st.rerun()

                with rc2:
                    if st.button("Cancel", key=f"sidebar_rename_cancel_{chat_id}", use_container_width=True):
                        st.session_state[f"rename_open_{chat_id}"] = False
                        st.rerun()

            if st.session_state.get("show_delete_confirm_for") == chat_id:
                st.sidebar.warning(f"Delete '{title}'?")
                dc1, dc2 = st.sidebar.columns(2)

                with dc1:
                    if st.button("Confirm", key=f"sidebar_delete_confirm_{chat_id}", use_container_width=True):
                        delete_chat(chat_id)
                        st.rerun()

                with dc2:
                    if st.button("Cancel", key=f"sidebar_delete_cancel_{chat_id}", use_container_width=True):
                        st.session_state.show_delete_confirm_for = None
                        st.rerun()

            st.sidebar.write("")

    st.sidebar.markdown('<div class="sidebar-block-label">Session</div>', unsafe_allow_html=True)

    if st.sidebar.button("Clear All Chats", key="sidebar_clear_all", use_container_width=True):
        clear_all_chats()
        st.rerun()

    if st.sidebar.button("Logout", key="sidebar_logout", use_container_width=True):
        for key in list(st.session_state.keys()):
            del st.session_state[key]
        st.rerun()