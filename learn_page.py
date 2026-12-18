import pandas as pd
import streamlit as st

import analyzer
import flow
import lessons
import sandbox
from data import sample_database, tiny_database
from tamil import tr

LESSONS = lessons.LESSONS
state = st.session_state
lang = state.lang
state.setdefault("done", set())
state.setdefault("lesson", 0)
state.setdefault("played", {})    # lesson number: the query in the 3D player
state.setdefault("feedback", {})  # lesson number: (correct, message)


def open_lesson(n: int):
    state.lesson = n


def submit(n: int):
    text = state[f"answer{n}"]
    ok, message = lessons.check(text, LESSONS[n], tiny_database(), sample_database())
    state.feedback[n] = (ok, message)
    state.played[n] = text
    if ok:
        state.celebrate = n not in state.done
        state.done.add(n)


n = state.lesson
lesson = LESSONS[n]
text = lesson["ta"] if lang == "ta" else lesson

top, progress = st.columns([3, 1], vertical_alignment="bottom", gap="large")
top.title(tr("See SQL move", lang))
progress.progress(len(state.done) / len(LESSONS), tr(f"{len(state.done)} of {len(LESSONS)} challenges solved", lang))

with st.container(horizontal=True, gap="small"):
    for i, item in enumerate(LESSONS):
        st.button(item["title"], key=f"lesson{i}", on_click=open_lesson, args=(i,),
                  type="primary" if i == n else "secondary",
                  icon=":material/check_circle:" if i in state.done else None)

st.markdown(text["idea"])

query = state.played.get(n, lesson["query"])
try:
    data = flow.build_flow(tiny_database(), analyzer.parse(query), lang)
except ValueError:  # the challenge box shows the reason
    query = lesson["query"]
    data = flow.build_flow(tiny_database(), analyzer.parse(query), lang)
st.iframe(flow.build_html(data), height=600)
if query != lesson["query"]:
    note, again = st.columns([3, 1], vertical_alignment="center")
    note.caption(tr("The player shows your own query now.", lang))
    again.button(tr("Show the example again", lang), on_click=state.played.pop, args=(n, None))

st.subheader(tr("Your turn", lang))
left, right = st.columns([1.2, 1], gap="large")
with left:
    st.markdown(text["task"])
    with st.form(f"form{n}", border=False):
        st.text_area(tr("Your query", lang), key=f"answer{n}", height=130, max_chars=2000, placeholder="SELECT ...")
        st.form_submit_button(tr("Check my query", lang), type="primary", icon=":material/check:", on_click=submit, args=(n,))
    if n in state.feedback:
        ok, message = state.feedback[n]
        if ok:
            st.success(f"{tr(message, lang)} {tr('Press Play above to watch your query.', lang)}")
            if n + 1 < len(LESSONS):
                st.button(tr(f"Next: {LESSONS[n + 1]['title']}", lang), icon=":material/arrow_forward:",
                          on_click=open_lesson, args=(n + 1,))
            elif len(state.done) == len(LESSONS):
                st.markdown(tr("You solved every challenge. Try your own query on the **Analyze a query** page.", lang))
        else:
            st.warning(tr(message, lang))
    with st.expander(tr("Hint", lang)):
        st.markdown(text["hint"])
    with st.expander(tr("Show the answer", lang)):
        st.code(lesson["answer"], language="sql")
with right:
    st.markdown(f"**{tr('Tables that you can use', lang)}**")
    # The tables of this challenge come first
    tables = sorted(sandbox.SCHEMA, key=lambda t: t not in lesson["answer"])
    for tab, table in zip(st.tabs(tables), tables):
        names, rows = sandbox.result(tiny_database(), analyzer.parse(f"SELECT * FROM {table}"))
        tab.dataframe(pd.DataFrame(rows, columns=names), hide_index=True, width="stretch", height=300)

if state.pop("celebrate", False):
    st.balloons()
