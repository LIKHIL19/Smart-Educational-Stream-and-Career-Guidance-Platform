import streamlit as st


def apply_global_styles() -> None:
    st.markdown(
        """
        <style>
        :root {
            --bg-main: #050505;
            --bg-soft: #0b0b0b;
            --panel: rgba(10, 10, 10, 0.92);
            --panel-2: rgba(16, 16, 16, 0.94);
            --panel-3: rgba(22, 22, 22, 0.95);
            --border: rgba(212, 175, 55, 0.18);
            --border-strong: rgba(212, 175, 55, 0.34);
            --text: #f5f2e8;
            --muted: #b9b0a0;
            --gold: #d4af37;
            --gold-soft: #f0d264;
            --gold-deep: #9f7d14;
            --danger: #c44545;
            --success: #2f9e6d;
            --shadow: 0 20px 70px rgba(0, 0, 0, 0.45);
            --radius-xl: 26px;
            --radius-lg: 20px;
            --radius-md: 14px;
        }

        .stApp {
            background:
                radial-gradient(circle at top center, rgba(212, 175, 55, 0.08), transparent 18%),
                linear-gradient(180deg, #040404 0%, #080808 100%);
            color: var(--text);
        }

        .block-container {
            max-width: 1460px;
            padding-top: 0.9rem;
            padding-bottom: 1.4rem;
        }

        [data-testid="stSidebar"] {
            background:
                linear-gradient(180deg, rgba(5, 5, 5, 0.98) 0%, rgba(10, 10, 10, 0.98) 100%);
            border-right: 1px solid rgba(212, 175, 55, 0.08);
        }

        [data-testid="stSidebar"] * {
            color: var(--text);
        }

        .sidebar-title {
            font-size: 1.24rem;
            font-weight: 800;
            letter-spacing: -0.03em;
            color: #fff8e7;
            margin-bottom: 1rem;
        }

        .sidebar-block-label {
            color: var(--gold-soft);
            font-size: 0.76rem;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 0.16em;
            margin-top: 0.7rem;
            margin-bottom: 0.45rem;
        }

        .sidebar-empty-state {
            padding: 0.85rem 0.95rem;
            border-radius: 14px;
            border: 1px dashed rgba(212, 175, 55, 0.18);
            color: var(--muted);
            background: rgba(14, 14, 14, 0.82);
            line-height: 1.55;
            font-size: 0.9rem;
        }

        .chat-item,
        .chat-item-active {
            padding: 0.78rem 0.9rem;
            border-radius: 14px;
            margin-bottom: 0.35rem;
            border: 1px solid rgba(212, 175, 55, 0.12);
            background: rgba(12, 12, 12, 0.84);
        }

        .chat-item-active {
            background: linear-gradient(180deg, rgba(22, 18, 8, 0.96), rgba(16, 16, 16, 0.96));
            border-color: var(--border-strong);
            box-shadow: 0 10px 24px rgba(212, 175, 55, 0.08);
        }

        .chat-item-title {
            font-size: 0.93rem;
            font-weight: 700;
            color: #fff8ea;
            line-height: 1.35;
        }

        .chat-item-meta {
            font-size: 0.78rem;
            color: var(--muted);
            margin-top: 0.22rem;
        }

        .hero-card {
            position: relative;
            overflow: hidden;
            background:
                linear-gradient(180deg, rgba(7, 7, 7, 0.98), rgba(12, 12, 12, 0.96));
            border: 1px solid rgba(212, 175, 55, 0.16);
            box-shadow: var(--shadow);
            border-radius: var(--radius-xl);
            padding: 1.65rem 1.7rem;
            margin-bottom: 1.05rem;
        }

        .hero-card::before {
            content: "";
            position: absolute;
            top: 0;
            left: 50%;
            width: 120px;
            height: 2px;
            transform: translateX(-50%);
            background: linear-gradient(90deg, transparent, var(--gold), transparent);
            opacity: 0.95;
        }

        .hero-eyebrow {
            color: rgba(245, 232, 195, 0.55);
            font-size: 0.82rem;
            font-weight: 700;
            letter-spacing: 0.28em;
            text-transform: uppercase;
            margin-bottom: 0.95rem;
            text-align: center;
        }

        .hero-title {
            font-size: 3.2rem;
            line-height: 1.04;
            font-weight: 900;
            color: #fcfbf7;
            text-align: center;
            letter-spacing: -0.06em;
            margin-bottom: 0.4rem;
        }

        .hero-title-accent {
            color: var(--gold);
            display: block;
        }

        .hero-subtitle {
            font-size: 1.04rem;
            color: var(--muted);
            line-height: 1.72;
            text-align: center;
            max-width: 900px;
            margin: 0.95rem auto 1.45rem auto;
        }

        .metric-grid {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 0.85rem;
            margin-top: 0.2rem;
        }

        .metric-card {
            background: rgba(8, 8, 8, 0.88);
            border: 1px solid rgba(212, 175, 55, 0.12);
            border-radius: 18px;
            padding: 0.95rem 1rem;
        }

        .metric-label {
            font-size: 0.76rem;
            color: var(--gold-soft);
            text-transform: uppercase;
            letter-spacing: 0.16em;
            margin-bottom: 0.26rem;
            font-weight: 800;
        }

        .metric-value {
            font-size: 1.18rem;
            font-weight: 800;
            color: #fffaf0;
        }

        .section-card {
            background: linear-gradient(180deg, rgba(8, 8, 8, 0.96), rgba(12, 12, 12, 0.94));
            border: 1px solid rgba(212, 175, 55, 0.14);
            border-radius: 18px;
            padding: 0.95rem 1rem 0.8rem 1rem;
            margin-bottom: 0.95rem;
            box-shadow: var(--shadow);
        }

        .section-title {
            color: #fff8eb;
            font-size: 1.02rem;
            font-weight: 800;
            margin-bottom: 0.2rem;
            letter-spacing: -0.02em;
        }

        .section-subtitle {
            color: var(--muted);
            font-size: 0.92rem;
            line-height: 1.6;
        }

        .quote-stage {
            background:
                linear-gradient(180deg, rgba(8, 8, 8, 0.96), rgba(12, 12, 12, 0.94));
            border: 1px solid rgba(212, 175, 55, 0.14);
            border-radius: 24px;
            padding: 1.35rem 1.35rem 1.05rem 1.35rem;
            margin-bottom: 1rem;
            box-shadow: var(--shadow);
        }

        .quote-tag {
            display: inline-block;
            padding: 0.28rem 0.62rem;
            border-radius: 999px;
            background: rgba(212, 175, 55, 0.10);
            color: var(--gold-soft);
            font-size: 0.76rem;
            font-weight: 800;
            letter-spacing: 0.1em;
            text-transform: uppercase;
            margin-bottom: 0.9rem;
        }

        .quote-text {
            color: #fff9ef;
            font-size: 1.34rem;
            line-height: 1.7;
            font-weight: 800;
            margin-bottom: 0.65rem;
            letter-spacing: -0.02em;
        }

        .quote-subtext {
            color: var(--muted);
            font-size: 0.94rem;
            line-height: 1.62;
        }

        .feature-card,
        .settings-card,
        .profile-card,
        .example-prompt-card {
            background: linear-gradient(180deg, rgba(10, 10, 10, 0.95), rgba(14, 14, 14, 0.94));
            border: 1px solid rgba(212, 175, 55, 0.12);
            border-radius: 20px;
            box-shadow: var(--shadow);
        }

        .feature-card {
            min-height: 165px;
            padding: 1rem;
        }

        .feature-title {
            font-size: 1.02rem;
            font-weight: 800;
            color: #fff8ec;
            margin-bottom: 0.45rem;
        }

        .feature-text {
            color: var(--muted);
            font-size: 0.94rem;
            line-height: 1.62;
        }

        .example-prompt-card {
            padding: 0.92rem 1rem;
            margin-bottom: 0.6rem;
            color: #eadfca;
            line-height: 1.58;
        }

        .auth-shell {
            max-width: 560px;
            margin: 4vh auto 0 auto;
        }

        .auth-card {
            background: linear-gradient(180deg, rgba(8, 8, 8, 0.97), rgba(12, 12, 12, 0.95));
            border: 1px solid rgba(212, 175, 55, 0.16);
            border-radius: 26px;
            padding: 1.45rem;
            box-shadow: var(--shadow);
        }

        .auth-title {
            font-size: 1.9rem;
            font-weight: 900;
            color: #fff8e8;
            margin-bottom: 0.22rem;
            letter-spacing: -0.04em;
        }

        .auth-subtitle {
            color: var(--muted);
            margin-bottom: 1rem;
            line-height: 1.58;
        }

        .chat-topbar {
            background: linear-gradient(180deg, rgba(8, 8, 8, 0.96), rgba(12, 12, 12, 0.94));
            border: 1px solid rgba(212, 175, 55, 0.14);
            border-radius: 22px;
            padding: 1rem 1.05rem;
            margin-bottom: 0.9rem;
            box-shadow: var(--shadow);
        }

        .chat-title-main {
            color: #fff8ea;
            font-size: 1.22rem;
            font-weight: 800;
            letter-spacing: -0.02em;
        }

        .chat-title-sub {
            color: var(--muted);
            font-size: 0.87rem;
            margin-top: 0.25rem;
        }

        .chat-shell {
            display: flex;
            flex-direction: column;
            gap: 0.95rem;
            margin-top: 0.4rem;
            margin-bottom: 0.9rem;
        }

        .chat-bubble-user,
        .chat-bubble-assistant {
            width: 100%;
            border-radius: 20px;
            padding: 1rem 1.1rem;
            border: 1px solid rgba(212, 175, 55, 0.10);
            box-shadow: 0 12px 35px rgba(0, 0, 0, 0.22);
            white-space: normal;
            line-height: 1.7;
            font-size: 0.99rem;
            overflow-wrap: break-word;
            word-break: break-word;
        }

        .chat-bubble-user {
            background: linear-gradient(180deg, rgba(32, 24, 8, 0.96), rgba(20, 16, 8, 0.95));
            color: #fff8eb;
            border-color: rgba(212, 175, 55, 0.18);
        }

        .chat-bubble-assistant {
            background: linear-gradient(180deg, rgba(9, 9, 9, 0.97), rgba(14, 14, 14, 0.95));
            color: #f8f3e7;
        }

        .chat-role {
            font-size: 0.74rem;
            text-transform: uppercase;
            letter-spacing: 0.12em;
            opacity: 0.82;
            margin-bottom: 0.42rem;
            font-weight: 800;
            color: var(--gold-soft);
        }

        .chat-content {
            line-height: 1.72;
        }

        .settings-card,
        .profile-card {
            padding: 1rem;
            margin-bottom: 1rem;
        }

        .assistant-note {
            background: rgba(12, 12, 12, 0.88);
            border: 1px solid rgba(212, 175, 55, 0.12);
            border-radius: 16px;
            padding: 0.95rem 1rem;
            color: var(--muted);
        }

        .small-muted {
            color: var(--muted);
            font-size: 0.88rem;
        }

        .stButton > button,
        .stDownloadButton > button {
            border-radius: 14px;
            border: 1px solid rgba(212, 175, 55, 0.34);
            background: linear-gradient(180deg, #e3c858 0%, #d4af37 100%);
            color: #111111 !important;
            font-weight: 800;
            min-height: 2.8rem;
            box-shadow: 0 10px 24px rgba(212, 175, 55, 0.14);
        }

        .stButton > button p,
        .stDownloadButton > button p,
        .stButton > button span,
        .stDownloadButton > button span,
        .stButton > button div,
        .stDownloadButton > button div {
            color: #111111 !important;
        }

        .stButton > button:hover,
        .stDownloadButton > button:hover {
            border-color: rgba(240, 210, 100, 0.58);
            filter: brightness(1.03);
        }

        div[data-baseweb="input"] > div,
        div[data-baseweb="textarea"] > div,
        div[data-baseweb="select"] > div {
            border-radius: 14px !important;
            background: rgba(10, 10, 10, 0.92) !important;
            border: 1px solid rgba(212, 175, 55, 0.12) !important;
        }

        div[data-baseweb="input"] input,
        div[data-baseweb="textarea"] textarea {
            color: #fff8ea !important;
        }

        div[data-testid="stChatInput"] textarea {
            background: rgba(10, 10, 10, 0.95) !important;
            color: #fff8ea !important;
        }

        .stTabs [data-baseweb="tab-list"] {
            gap: 0.45rem;
        }

        .stTabs [data-baseweb="tab"] {
            background: rgba(10, 10, 10, 0.78);
            border: 1px solid rgba(212, 175, 55, 0.10);
            border-radius: 12px 12px 0 0;
            color: var(--text);
            padding: 0.56rem 0.92rem;
        }

        .stExpander {
            border: 1px solid rgba(212, 175, 55, 0.12) !important;
            border-radius: 16px !important;
            background: rgba(11, 11, 11, 0.80) !important;
        }

        hr {
            border-color: rgba(212, 175, 55, 0.12);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero(user_name: str, total_chats: int, total_messages: int, mode_label: str) -> None:
    st.markdown(
        f"""
        <div class="hero-card">
            <div class="hero-eyebrow">Career Growth Workspace</div>
            <div class="hero-title">
                Build your future
                <span class="hero-title-accent">with clarity.</span>
            </div>
            <div class="hero-subtitle">
                Ask smarter questions about careers, courses, exams, streams, and skills.
                Use the workspace to move from confusion to direction.
            </div>
            <div class="metric-grid">
                <div class="metric-card">
                    <div class="metric-label">User</div>
                    <div class="metric-value">{user_name}</div>
                </div>
                <div class="metric-card">
                    <div class="metric-label">Chats</div>
                    <div class="metric-value">{total_chats}</div>
                </div>
                <div class="metric-card">
                    <div class="metric-label">Messages</div>
                    <div class="metric-value">{total_messages} • {mode_label}</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_section_header(title: str, subtitle: str = "") -> None:
    subtitle_html = f'<div class="section-subtitle">{subtitle}</div>' if subtitle else ""
    st.markdown(
        f"""
        <div class="section-card">
            <div class="section-title">{title}</div>
            {subtitle_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_brand() -> None:
    st.sidebar.markdown(
        """
        <div class="sidebar-title">Career Guidance Assistant</div>
        """,
        unsafe_allow_html=True,
    )


def render_auth_header() -> None:
    st.markdown(
        """
        <div class="auth-shell">
            <div class="auth-card">
                <div class="auth-title">Welcome</div>
                <div class="auth-subtitle">
                    Sign in or create an account to enter the career guidance workspace.
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )