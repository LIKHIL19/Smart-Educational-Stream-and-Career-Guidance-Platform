from __future__ import annotations

import streamlit as st

from chat_manager import clear_all_chats, create_new_chat
from ui_styles import render_sidebar_brand


def render_settings_page() -> None:
    st.markdown(
        """
        <div class="chat-topbar">
            <div>
                <div class="chat-title-main">Settings</div>
                <div class="chat-title-sub">Workspace controls and frontend behavior preferences.</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown('<div class="settings-card">', unsafe_allow_html=True)
    st.subheader("Workspace Preferences")

    current_debug = st.session_state.get("debug_mode", False)

    settings_debug_value = st.toggle(
        "Enable Debug Details",
        value=current_debug,
        key="settings_debug_mode",
        help="Show intent, route, warnings, KG context, and RAG context in chat responses.",
    )

    if settings_debug_value != current_debug:
        st.session_state["debug_mode"] = settings_debug_value
        st.rerun()

    st.write("")

    st.markdown(
        """
        <div class="assistant-note">
            <div><strong>Theme</strong></div>
            <div class="small-muted" style="margin-top: 0.5rem;">
                This interface uses a fixed premium black and gold theme.
                Theme switching is intentionally disabled to preserve UI consistency.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div class="settings-card">', unsafe_allow_html=True)
    st.subheader("Chat Controls")

    if st.button("Create New Chat", key="settings_new_chat", use_container_width=True):
        create_new_chat()
        st.rerun()

    if st.button("Clear All Chats", key="settings_clear_all", use_container_width=True):
        clear_all_chats()
        st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)