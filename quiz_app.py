import base64
import io
import json
import os
import random
import re
import tempfile
import threading
import time
import uuid
from pathlib import Path

import streamlit as st
from streamlit_autorefresh import st_autorefresh

# ================= BRAND CONFIGURATION (edit here) =================
SCHOOL_NAME = "Tanzeel Colleges International"
SCHOOL_LOCATION = "Mararaba, Nasarawa State"
SCHOOL_MOTTO = "Nurtured For Purpose"
QUIZ_TITLE = "Virtual Live Quiz Competition"
LOGO_FILE = Path("logo.jpeg")  # put the school logo next to this file

COLOR_PRIMARY = "#0F3D3E"   # deep teal-green
COLOR_ACCENT = "#C9A227"    # gold
COLOR_BG = "#F6F4EE"
COLOR_INK = "#1B2A2B"

def footer():
    st.markdown(
        f"""<div class="devfoot">
        &copy; {time.strftime('%Y')} {SCHOOL_NAME}. All rights reserved.<br>
        Developed by <b>SYNOVANTA GLOBAL TECHNOLOGIES LTD</b>.</div>""",
        unsafe_allow_html=True,
    )

# Set the password in .streamlit/secrets.toml (TEACHER_PASSWORD = "...") or as an env var.
try:
    TEACHER_PASSWORD = st.secrets.get("TEACHER_PASSWORD", None)
except Exception:
    TEACHER_PASSWORD = None
TEACHER_PASSWORD = TEACHER_PASSWORD or os.getenv("TEACHER_PASSWORD", "letmein")

QUESTIONS_FILE = Path("questions.json")
STATE_FILE = Path("game_state.json")
_LOCK = threading.Lock()


# ================= STATE (atomic, thread-safe) =================
def load_questions():
    with open(QUESTIONS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _new_state(n):
    return {
        "run_id": uuid.uuid4().hex[:8],
        "current_q_index": -1,
        "players": {},
        "question_order": random.sample(range(n), n),
        "started": False,
        "finished": False,
        "reveal_explanation": False,
        "last_update": time.time(),
    }


def load_state():
    with open(STATE_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_state(state):
    state["last_update"] = time.time()
    fd, tmp = tempfile.mkstemp(dir=".", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(state, f)
    os.replace(tmp, STATE_FILE)  # atomic: readers never see a half-written file


def init_state(n):
    with _LOCK:
        if not STATE_FILE.exists():
            save_state(_new_state(n))
    return load_state()


def reset_state(n):
    with _LOCK:
        save_state(_new_state(n))
    return load_state()


def clean_name(raw):
    return re.sub(r"\s+", " ", raw).strip().title()


def add_player(name):
    with _LOCK:
        state = load_state()
        if name not in state["players"]:
            state["players"][name] = {"score": 0, "answered_qs": []}
            save_state(state)
        return state


def get_current_question(state, questions):
    idx = state["current_q_index"]
    if idx < 0:
        return None
    q = questions[state["question_order"][idx]]
    return {
        "q_index": idx,
        "text": q["question"],
        "options": q["options"],
        "answer": q["answer"],
        "explanation": q.get("explanation", "No explanation provided."),
    }


def submit_answer(player, q_index, chosen, questions):
    with _LOCK:
        state = load_state()
        p = state["players"].get(player)
        if p is None:
            return None, None
        q = questions[state["question_order"][q_index]]
        correct = q["answer"]
        if q_index not in p["answered_qs"]:
            if chosen == correct:
                p["score"] += 1
            p["answered_qs"].append(q_index)
            save_state(state)
        return chosen == correct, correct


def ranking(state):
    return sorted(state["players"].items(), key=lambda kv: (-kv[1]["score"], kv[0]))


# ================= BRANDING / STYLE =================
@st.cache_data
def _logo_b64(path, mtime):
    from PIL import Image, ImageDraw
    im = Image.open(path).convert("RGBA")
    w, h = im.size
    for corner in [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]:
        ImageDraw.floodfill(im, corner, (0, 0, 0, 0), thresh=60)  # outer black -> transparent
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()


def logo_html(size=120):
    if LOGO_FILE.exists():
        b64 = _logo_b64(str(LOGO_FILE), LOGO_FILE.stat().st_mtime)
        return f'<img class="logo" src="data:image/png;base64,{b64}" style="height:{size}px" alt="logo">'
    initials = "".join(w[0] for w in SCHOOL_NAME.split()[:2]).upper()
    return f'<div class="logo crest" style="height:{size}px;width:{size}px">{initials}</div>'

def inject_css():
    st.markdown(
        f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Sora:wght@600;700&family=Source+Sans+3:wght@400;600&display=swap');
:root {{ --pri:{COLOR_PRIMARY}; --acc:{COLOR_ACCENT}; --bg:{COLOR_BG}; --ink:{COLOR_INK}; }}

#MainMenu, footer {{ visibility:hidden; }}
header[data-testid="stHeader"] {{ background:transparent; }}

.stApp {{ background:var(--bg); color:var(--ink); font-family:'Source Sans 3',sans-serif; }}
.block-container {{ max-width:1000px; padding-top:1rem; }}
h1,h2,h3,h4 {{ font-family:'Sora',sans-serif; color:var(--pri); }}
.stApp p, .stApp label, .stApp li {{ color:var(--ink); }}

.hero {{ display:flex; align-items:center; justify-content:flex-start; gap:1.5rem; background:var(--pri);
  padding:1.2rem 1.8rem; border-radius:16px; border-bottom:5px solid var(--acc); }}
.hero .txt {{ flex:1; display:flex; flex-direction:column; align-items:center; text-align:center; gap:.25rem; }}

.hero .logo {{ object-fit:contain; flex-shrink:0; }}

.hero h1 {{ color:#fff; margin:0; padding:0; font-size:1.5rem; line-height:1.2; }}
.hero .sub {{ color:#E8DFC0; margin:0; font-size:.95rem; line-height:1.3; }}
.hero .quiz {{ color:var(--acc); font:600 1.1rem 'Sora',sans-serif; margin-top:.4rem; }}


section[data-testid="stSidebar"] {{ background:linear-gradient(180deg,#0F3D3E 0%,#1B6B5F 60%,#C9A227 150%);
  border-right:4px solid var(--acc); }}
section[data-testid="stSidebar"] label, section[data-testid="stSidebar"] p {{ color:#fff !important; font-weight:600; }}
section[data-testid="stSidebar"] [data-baseweb="select"] > div,
section[data-testid="stSidebar"] input {{ background:#fff !important; border-radius:10px; }}
section[data-testid="stSidebar"] [data-baseweb="select"] *, section[data-testid="stSidebar"] input {{ color:var(--ink) !important; }}


.brief {{ margin-top:1.5rem; padding:1rem; background:rgba(255,255,255,.12); border-left:4px solid var(--acc);
  border-radius:10px; font-size:.9rem; line-height:1.5; }}
.brief div {{ color:#fff !important; margin-bottom:.5rem; }}
.brief .brief-title {{ color:var(--acc) !important; font:700 1rem 'Sora',sans-serif; }}


.qcard {{ background:#fff; border:1px solid #e3dfd2; border-left:6px solid var(--acc);
  border-radius:12px; padding:1.1rem 1.4rem; margin:.8rem 0; font-size:1.25rem; font-weight:600; }}
.qmeta {{ color:#6b7a7b; font-size:.9rem; margin-bottom:.2rem; }}

div.stButton > button {{ background:var(--pri); color:#fff; border:none; border-radius:10px;
  padding:.55em 1.3em; font-weight:600; }}
div.stButton > button:hover {{ background:#165456; color:#fff; border:none; }}
div.stButton > button:focus-visible {{ outline:3px solid var(--acc); }}

div.stButton > button p {{ color:#fff !important; }}
div.stButton > button:hover p {{ color:#fff !important; }}
div.stButton > button:disabled {{ background:#8a9a9a; opacity:.7; }}
div.stButton > button:disabled p {{ color:#fff !important; }}

div[role="radiogroup"] label {{ background:#fff; border:1px solid #d9d4c3; border-radius:10px;
  padding:.65rem 1rem; margin-bottom:.4rem; width:100%; }}

.fb {{ border-radius:12px; padding:.9rem 1.2rem; font-weight:600; margin:.6rem 0; }}
.fb.ok {{ background:#E3F3E6; color:#1B6B2F; border:1px solid #9ACFA6; }}
.fb.no {{ background:#FBE7E4; color:#A32A1E; border:1px solid #E4A9A1; }}

.lb {{ display:flex; justify-content:space-between; padding:.5rem .9rem; margin:.3rem 0;
  background:#fff; border-radius:10px; border:1px solid #e3dfd2; }}
.lb.top {{ border-left:5px solid var(--acc); font-weight:600; }}
.podium {{ display:flex; gap:1rem; justify-content:center; align-items:flex-end; margin:1rem 0; }}
.podium div {{ flex:1; max-width:220px; text-align:center; background:#fff; border:1px solid #e3dfd2;
  border-top:6px solid var(--acc); border-radius:12px; padding:1rem .5rem; }}
.podium .p1 {{ padding-top:2rem; background:var(--pri); color:#fff; }}
.podium .p1 b, .podium .p1 span {{ color:#fff; }}

.devfoot {{ margin-top:2.5rem; padding:1rem 1.4rem; background:var(--pri); color:#E8DFC0;
  border-top:4px solid var(--acc); border-radius:12px; text-align:center; font-size:.88rem; line-height:1.6; }}
.devfoot b {{ color:#fff; font-family:'Sora',sans-serif; }}

@media (max-width:640px) {{ .hero {{ flex-direction:column; }} .podium {{ flex-direction:column; }} }}

</style>
""",
        unsafe_allow_html=True,
    )


def header():
    motto = f"<div class='sub'>{SCHOOL_MOTTO}</div>" if SCHOOL_MOTTO else ""
    st.markdown(
        f"""<div class="hero">{logo_html(120)}<div class="txt">
        <h1>{SCHOOL_NAME.upper()}</h1>
        <div class="sub">{SCHOOL_LOCATION}</div>{motto}
        <div class="quiz">{QUIZ_TITLE}</div></div></div>""",
        unsafe_allow_html=True,
    )



def feedback(is_correct, correct, explanation):
    if is_correct:
        st.markdown('<div class="fb ok">Correct! Well done.</div>', unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="fb no">Not quite. Correct answer: {correct}</div>', unsafe_allow_html=True)
    if explanation:
        st.info(f"Explanation: {explanation}")


def leaderboard(state, limit=None, highlight=None):
    rows = ranking(state)[:limit] if limit else ranking(state)
    if not rows:
        st.write("No players yet.")
        return
    medals = {1: "🥇", 2: "🥈", 3: "🥉"}
    for i, (n, d) in enumerate(rows, 1):
        cls = "lb top" if (i <= 3 or n == highlight) else "lb"
        st.markdown(
            f'<div class="{cls}"><span>{medals.get(i, i)} &nbsp;{n}</span><span>{d["score"]} pts</span></div>',
            unsafe_allow_html=True,
        )


def podium(state):
    top = ranking(state)[:3]
    if not top:
        return
    order = [(1, top[1]) if len(top) > 1 else None, (0, top[0]), (2, top[2]) if len(top) > 2 else None]
    cells = ""
    for item in order:
        if item:
            pos, (n, d) = item
            cells += f'<div class="p{pos+1}"><span>{["1st","2nd","3rd"][pos]}</span><br><b>{n}</b><br><span>{d["score"]} pts</span></div>'
    st.markdown(f'<div class="podium">{cells}</div>', unsafe_allow_html=True)


# ================= APP =================
# ================= APP =================
st.set_page_config(page_title=f"{SCHOOL_NAME} | {QUIZ_TITLE}", page_icon="🏆" if not LOGO_FILE.exists() else str(LOGO_FILE), layout="wide", initial_sidebar_state="expanded")

inject_css()
header()


def sidebar_brief():
    st.sidebar.markdown(
        """<div class="brief">
        <div class="brief-title">About this platform</div>
        <div>A virtual live quiz platform where teachers run real-time quiz competitions and students join from any device.</div>
        <div>Every student gets the same questions, instant feedback with explanations, and a live leaderboard to track progress.</div>
        <div>Built to make revision engaging, build confidence and encourage healthy competition across the school.</div>
        </div>""",
        unsafe_allow_html=True,
    )

try:
    questions = load_questions()
except Exception as e:
    st.error(f"Could not load questions.json: {e}")
    st.stop()

state = init_state(len(questions))
mode = st.sidebar.selectbox("Choose mode", ["Student", "Teacher / Admin"], key="mode_selector")


mode = st.sidebar.selectbox("Choose mode", ["Student", "Teacher / Admin"], key="mode_selector")
sidebar_brief()


# ---------- TEACHER ----------
if mode == "Teacher / Admin":
    pw = st.sidebar.text_input("Teacher password", type="password", key="teacher_pw")
    if pw != TEACHER_PASSWORD:
        st.warning("Enter the teacher password in the sidebar to open the controls.")
    else:
        st_autorefresh(interval=4000, key="teacher_refresh")
        st.subheader("Quiz Master Controls")
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            if st.button("Start / Restart", key="start_btn"):
                state = reset_state(len(questions))
                state.update(started=True, current_q_index=0)
                save_state(state)
        with c2:
            if st.button("Next question", key="next_btn"):
                state = load_state()
                if not state["started"]:
                    st.warning("Start the quiz first.")
                elif state["current_q_index"] < len(state["question_order"]) - 1:
                    state["current_q_index"] += 1
                    state["reveal_explanation"] = False
                    save_state(state)
                else:
                    state["finished"] = True
                    save_state(state)
        with c3:
            if st.button("End quiz", key="end_btn"):
                state = load_state()
                state["finished"] = True
                save_state(state)
        with c4:
            if st.button("Reveal answer", key="reveal_btn"):
                state = load_state()
                state["reveal_explanation"] = True
                save_state(state)

        state = load_state()
        total = len(state["question_order"])
        answered = sum(1 for p in state["players"].values() if state["current_q_index"] in p["answered_qs"])
        m1, m2, m3 = st.columns(3)
        m1.metric("Players joined", len(state["players"]))
        m2.metric("Question", f"{max(state['current_q_index'] + 1, 0)} / {total}")
        m3.metric("Answered this question", answered)

        if state["finished"]:
            st.subheader("Final Results")
            podium(state)

        st.subheader("Live Leaderboard")
        leaderboard(state)

        st.subheader("Question Preview")
        q = get_current_question(state, questions)
        if q:
            st.markdown(f'<div class="qcard">Q{q["q_index"]+1}. {q["text"]}</div>', unsafe_allow_html=True)
            for opt in q["options"]:
                st.write(opt)
            if state.get("reveal_explanation"):
                st.success(f"Correct answer: {q['answer']}")
                st.info(f"Explanation: {q['explanation']}")
        else:
            st.write("No question is active. Press Start / Restart to begin.")

# ---------- STUDENT ----------
else:
    st_autorefresh(interval=3000, key="student_refresh")
    raw = st.text_input("Enter your full name (as in the register)", key="student_name")
    name = clean_name(raw)
    if not name:
        st.info("Type your name above to join the quiz.")
        footer()
        st.stop()

    state = add_player(name)
    st.write(f"Welcome, **{name}**.")

    q = get_current_question(state, questions)
    me = state["players"][name]

    if state.get("finished"):
        st.success("The quiz has ended. Thank you for taking part!")
        podium(state)
        pos = [n for n, _ in ranking(state)].index(name) + 1
        st.markdown(f"#### Your result: **{me['score']} points**, position **{pos}** of {len(state['players'])}")
        leaderboard(state, limit=10, highlight=name)
    elif not state.get("started") or q is None:
        st.info("Waiting for the quiz master to start. This page updates by itself.")
    else:
        total = len(state["question_order"])
        st.progress((q["q_index"] + 1) / total)
        st.markdown(
            f'<div class="qmeta">Question {q["q_index"]+1} of {total}</div><div class="qcard">{q["text"]}</div>',
            unsafe_allow_html=True,
        )

        fb_key = f"fb_{state['run_id']}_{name}_{q['q_index']}"
        already = q["q_index"] in me["answered_qs"]

        if already:
            if fb_key in st.session_state:
                feedback(*st.session_state[fb_key])
            else:
                st.info("Answer received.")
            st.caption("Waiting for the quiz master to move to the next question.")
        else:
            choice = st.radio("Choose one option:", q["options"], index=None,
                              key=f"choice_{state['run_id']}_{name}_{q['q_index']}")
            if st.button("Submit answer", key=f"submit_{state['run_id']}_{q['q_index']}_{name}", disabled=choice is None):
                res, correct = submit_answer(name, q["q_index"], choice, questions)
                st.session_state[fb_key] = (res, correct, q["explanation"])
                st.rerun()

        if state.get("reveal_explanation") and already:
            st.info(f"Teacher's note: {q['explanation']}")

        st.markdown("#### Your score")
        st.write(f"**{me['score']} points**")
        st.markdown("#### Top 10")
        leaderboard(state, limit=10, highlight=name)

footer()


