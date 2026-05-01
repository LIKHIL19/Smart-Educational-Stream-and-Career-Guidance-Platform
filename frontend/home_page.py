from __future__ import annotations

import html
from typing import Optional, Dict, Any, List

import streamlit as st

from chat_manager import (
    create_new_chat,
    get_recent_chats,
    get_total_messages,
)
from ui_styles import render_hero


QUOTES: List[str] = [
    "Your future does not improve by accident. It improves when you decide to act with discipline.",
    "You do not need perfect clarity to begin. You need the courage to take the next correct step.",
    "Confidence grows when effort becomes consistent, not when motivation becomes temporary.",
    "Big goals stop looking impossible when you break them into smaller daily actions.",
    "The student who keeps learning quietly will outrun the student who only keeps planning loudly.",
    "You are not behind. You are only wasting time if you stop moving.",
    "Direction matters more than speed. Start right, then build momentum.",
    "A strong future is built by asking better questions and doing the hard work honestly.",
]


def init_quote_state() -> None:
    if "quote_index" not in st.session_state:
        st.session_state.quote_index = 0


def next_quote() -> None:
    init_quote_state()
    st.session_state.quote_index = (st.session_state.quote_index + 1) % len(QUOTES)


def previous_quote() -> None:
    init_quote_state()
    st.session_state.quote_index = (st.session_state.quote_index - 1) % len(QUOTES)


def render_home_page(user: Optional[Dict[str, Any]] = None) -> None:
    init_quote_state()

    display_name = (user or {}).get("name", "User")
    total_chats = len(st.session_state.get("chats", {}))
    total_messages = get_total_messages()
    mode_label = "Debug" if st.session_state.get("debug_mode", False) else "Standard"

    render_hero(
        user_name=display_name,
        total_chats=total_chats,
        total_messages=total_messages,
        mode_label=mode_label,
    )

    current_quote = QUOTES[st.session_state.quote_index]

    st.markdown(
        f"""
        <div class="quote-stage">
            <div class="quote-tag">Confidence Builder</div>
            <div class="quote-text">{html.escape(current_quote)}</div>
            <div class="quote-subtext">
                Use this workspace to turn uncertainty into direction. Keep asking, keep refining, keep moving.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    qcol1, qcol2, qcol3 = st.columns([1, 1, 4], gap="small")
    with qcol1:
        if st.button("Previous", key="quote_prev", use_container_width=True):
            previous_quote()
            st.rerun()
    with qcol2:
        if st.button("Next", key="quote_next", use_container_width=True):
            next_quote()
            st.rerun()

    st.write("")

    quick_col1, quick_col2, quick_col3 = st.columns(3, gap="medium")

    with quick_col1:
        st.markdown(
            """
            <div class="feature-card">
                <div class="feature-title">Explore Careers</div>
                <div class="feature-text">
                    Discover possible roles based on stream, interests, and long-term goals.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Try Career Guidance", key="home_quick_career", use_container_width=True):
            create_new_chat()
            st.rerun()

    with quick_col2:
        st.markdown(
            """
            <div class="feature-card">
                <div class="feature-title">Plan After 10th / 12th</div>
                <div class="feature-text">
                    Ask structured questions about courses, streams, pathways, and next academic steps.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Start Planning", key="home_quick_plan", use_container_width=True):
            create_new_chat()
            st.rerun()

    with quick_col3:
        st.markdown(
            """
            <div class="feature-card">
                <div class="feature-title">Exams and Skills</div>
                <div class="feature-text">
                    Ask about exams, eligibility, preparation paths, and skill-building priorities.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Ask About Exams", key="home_quick_exam", use_container_width=True):
            create_new_chat()
            st.rerun()

    st.write("")

    st.markdown(
        """
        <div class="sidebar-block-label" style="margin-bottom:0.7rem;">Example Prompts</div>
        """,
        unsafe_allow_html=True,
    )

    example_prompts = [
        "What can I study after completing my 10th grade?",
        "Suggest career options for a student interested in design and creativity.",
        "What exams can I write after degree for government jobs?",
        "What skills are required to become a data scientist?",
    ]

    for example in example_prompts:
        st.markdown(
            f'<div class="example-prompt-card">{html.escape(example)}</div>',
            unsafe_allow_html=True,
        )

    st.write("")

    st.markdown(
        """
        <div class="sidebar-block-label" style="margin-bottom:0.7rem;">Recent Chats</div>
        """,
        unsafe_allow_html=True,
    )

    recent = get_recent_chats(limit=4)
    if not recent:
        st.markdown(
            """
            <div class="sidebar-empty-state">
                No recent chats yet.<br>Create a new conversation to get started.
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        for chat_id, chat_data in recent:
            title = html.escape(chat_data.get("title", "Untitled"))
            updated_at = html.escape(chat_data.get("updated_at", ""))
            st.markdown(
                f"""
                <div class="chat-item">
                    <div class="chat-item-title">{title}</div>
                    <div class="chat-item-meta">{updated_at}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("Open Chat", key=f"home_open_{chat_id}", use_container_width=True):
                st.session_state.current_chat_id = chat_id
                st.session_state.current_page = "Chat"
                st.rerun()