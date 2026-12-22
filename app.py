"""Streamlit entry point. Never share a writable workspace across visitors."""

from datetime import date, timedelta

import streamlit as st

from orchestrator import Orchestrator
from qa_system import TOPICS, generation_enabled

st.set_page_config(
    page_title="Healthcare Agent Framework", page_icon="🩺", layout="centered"
)

if "workspace_v2" not in st.session_state:
    st.session_state.workspace_v2 = Orchestrator()
    st.session_state.history = []

agent = st.session_state.workspace_v2
history = st.session_state.history
tomorrow = (date.today() + timedelta(days=1)).isoformat()

with st.sidebar:
    st.header("Demo workspace")
    st.caption("Fictional records only. Your changes last for this browser session.")
    if st.button("Reset demo", use_container_width=True):
        agent.db.conn.close()
        del st.session_state.workspace_v2
        st.session_state.history = []
        st.rerun()
    st.subheader("Try these commands")
    st.caption("Copy one command at a time. You can combine lookups on separate lines.")
    for example in (
        "summary for Sarah Tancredi",
        "get appointments for Michael Chen",
        f"book appointment for Alex Ray on {tomorrow} at City Clinic",
        "enter note: Alex Ray, 2001-07-25, Follow-up requested",
        "update note for Alex Ray: Visit completed",
        "delete notes for Alex Ray",
    ):
        st.code(example, language=None, wrap_lines=True)
    st.caption(
        "Use the full name. Delete requires a second confirmation. Type cancel to stop."
    )
    st.subheader("Study library")
    for topic in TOPICS:
        st.link_button(topic["title"], topic["url"])
    st.caption("Source summaries based on World Health Organization fact sheets.")
    if generation_enabled():
        st.caption(
            "AI explanations enabled. Only library facts and a preset focus go to OpenAI."
        )
    else:
        st.caption("Local retrieval mode. No external model requests.")

st.title("Healthcare Agent Framework")
st.write(
    "Explore a health topic, check fictional notes or practise scheduling a visit."
)
st.info(
    "Educational demo only. Never enter real patient details. This app cannot diagnose, "
    "provide treatment or book a real appointment."
)

if not history:
    st.subheader("Choose a starting point")
    options = {
        "Study hypertension": "What are the symptoms of hypertension?",
        "Read a sample note": "Summary for Sarah Tancredi",
        "Schedule a visit": "Schedule an appointment",
    }
    for column, (label, question) in zip(st.columns(3), options.items()):
        if column.button(label, use_container_width=True):
            st.session_state.example = question
            st.rerun()

for role, text in history:
    with st.chat_message(role):
        st.text(text)

if "booking" in agent.state:
    st.caption("Scheduling in progress · Type cancel to stop.")
elif "deletion" in agent.state:
    st.caption("Waiting for confirmation · Type confirm delete or cancel.")

query = st.chat_input("Ask a study question or enter a demo command", max_chars=1000)
query = query or st.session_state.pop("example", None)
if query:
    with st.spinner("Checking your request…"):
        result = agent.run(query)
    history.extend([("user", query), ("assistant", result)])
    del history[:-40]
    st.rerun()
