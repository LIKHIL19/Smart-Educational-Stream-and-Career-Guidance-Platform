import streamlit as st

from database import get_user, load_users, save_users
from ui_styles import render_section_header


def profile_page() -> None:
    email = st.session_state.get("user")
    user = get_user(email) if email else None

    render_section_header(
        "Profile",
        "Manage your account details and preference fields used inside the workspace.",
    )

    if not user:
        st.error("User not found.")
        return

    col_left, col_right = st.columns([1.6, 1], gap="large")

    with col_left:
        st.markdown('<div class="profile-card">', unsafe_allow_html=True)
        st.subheader("Basic Details")

        name = st.text_input("Name", value=user.get("name", ""))
        education = st.text_input("Education Level", value=user.get("education", ""))
        interests = st.text_area("Interests", value=user.get("interests", ""), height=140)
        stream = st.text_input("Preferred Stream", value=user.get("stream", ""))

        if st.button("Save Profile", use_container_width=True):
            users = load_users()
            if email in users:
                users[email]["name"] = name.strip()
                users[email]["education"] = education.strip()
                users[email]["interests"] = interests.strip()
                users[email]["stream"] = stream.strip()
                save_users(users)
                st.success("Profile updated successfully.")
                st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown('<div class="profile-card">', unsafe_allow_html=True)
        st.subheader("Change Password")

        current_password = st.text_input("Current Password", type="password")
        new_password = st.text_input("New Password", type="password")
        confirm_new_password = st.text_input("Confirm New Password", type="password")

        if st.button("Update Password", use_container_width=True):
            if current_password != user.get("password"):
                st.error("Current password is incorrect.")
            elif not new_password.strip():
                st.error("New password cannot be empty.")
            elif len(new_password.strip()) < 4:
                st.error("New password must be at least 4 characters.")
            elif new_password != confirm_new_password:
                st.error("New passwords do not match.")
            else:
                users = load_users()
                if email in users:
                    users[email]["password"] = new_password.strip()
                    save_users(users)
                    st.success("Password changed successfully.")
                    st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)

    with col_right:
        st.markdown('<div class="profile-card">', unsafe_allow_html=True)
        st.subheader("Account Snapshot")

        st.markdown(
            f"""
            <div class="side-info-card">
                <div class="side-info-label">Email</div>
                <div class="side-info-value">{email}</div>
            </div>
            <div class="side-info-card">
                <div class="side-info-label">Name</div>
                <div class="side-info-value">{user.get("name", "") or "Not set"}</div>
            </div>
            <div class="side-info-card">
                <div class="side-info-label">Education</div>
                <div class="side-info-value">{user.get("education", "") or "Not set"}</div>
            </div>
            <div class="side-info-card">
                <div class="side-info-label">Preferred Stream</div>
                <div class="side-info-value">{user.get("stream", "") or "Not set"}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown('<div class="profile-card">', unsafe_allow_html=True)
        st.subheader("Session")

        if st.button("Go to Home", use_container_width=True):
            st.session_state.current_page = "Home"
            st.rerun()

        if st.button("Logout", use_container_width=True):
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)