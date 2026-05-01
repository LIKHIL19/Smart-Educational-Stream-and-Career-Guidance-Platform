import re
import streamlit as st

from database import add_user, get_user
from ui_styles import render_auth_header


def _valid_email(email: str) -> bool:
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email.strip()))


def auth_page():
    render_auth_header()

    st.markdown('<div class="auth-shell">', unsafe_allow_html=True)
    st.markdown('<div class="auth-card">', unsafe_allow_html=True)

    login_tab, register_tab = st.tabs(["Login", "Register"])

    with login_tab:
        st.markdown('<div class="small-muted">Access your existing workspace.</div>', unsafe_allow_html=True)
        login_email = st.text_input("Email", key="login_email")
        login_password = st.text_input("Password", type="password", key="login_password")

        if st.button("Login", use_container_width=True, key="login_btn"):
            email = login_email.strip().lower()
            password = login_password.strip()

            if not email or not password:
                st.error("Enter both email and password.")
                return

            user = get_user(email)
            if not user:
                st.error("Account not found.")
                return

            if user.get("password") != password:
                st.error("Incorrect password.")
                return

            st.session_state.user = email
            st.session_state.current_page = "Chat"
            st.success("Login successful.")
            st.rerun()

    with register_tab:
        st.markdown('<div class="small-muted">Create a new workspace account.</div>', unsafe_allow_html=True)
        reg_name = st.text_input("Full Name", key="reg_name")
        reg_email = st.text_input("Email Address", key="reg_email")
        reg_password = st.text_input("Password", type="password", key="reg_password")
        reg_confirm = st.text_input("Confirm Password", type="password", key="reg_confirm")

        if st.button("Create Account", use_container_width=True, key="register_btn"):
            name = reg_name.strip()
            email = reg_email.strip().lower()
            password = reg_password.strip()
            confirm = reg_confirm.strip()

            if not name or not email or not password or not confirm:
                st.error("Fill all fields.")
                return

            if not _valid_email(email):
                st.error("Enter a valid email address.")
                return

            if len(password) < 4:
                st.error("Password must be at least 4 characters.")
                return

            if password != confirm:
                st.error("Passwords do not match.")
                return

            if get_user(email):
                st.error("User already exists.")
                return

            add_user(
                email,
                {
                    "name": name,
                    "password": password,
                    "education": "",
                    "interests": "",
                    "stream": "",
                },
            )

            st.success("Registration successful. You can now login.")

    st.markdown("</div>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)