from datetime import datetime

import pandas as pd
import streamlit as st
from sqlglot import exp

import analyzer
import board3d
import flow
import sandbox
from data import sample_database, tiny_database
from tamil import tr

lang = st.session_state.lang

EXAMPLES = {
    "Slow: year filter": """SELECT c.name, SUM(o.total) AS spent
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE YEAR(o.order_date) = 2026
  AND o.status = 'refunded'
GROUP BY c.id, c.name
ORDER BY spent DESC
LIMIT 10""",
    "Missing index": """SELECT id, total, order_date
FROM orders
WHERE customer_id = 42
ORDER BY order_date DESC""",
    "Subquery per row": """SELECT p.name,
  (SELECT SUM(i.quantity) FROM order_items i
   WHERE i.product_id = p.id) AS sold
FROM products p
WHERE p.category = 'Books'
LIMIT 5""",
    "Wildcard search": """SELECT *
FROM customers
WHERE email LIKE '%99@example.com'""",
    "Above the average": """SELECT id, total
FROM orders
WHERE total > (SELECT AVG(total) FROM orders)""",
    "Already good": """SELECT name, city
FROM customers
WHERE id = 100""",
}
SHOWN = {"High": ":red-badge[High]", "Medium": ":orange-badge[Medium]", "Low": ":gray-badge[Low]"}
RANK = {"": 0, "Low": 1, "Medium": 2, "High": 3}


@st.cache_data(show_spinner=False, max_entries=100)
def stage_counts(text: str) -> dict:
    return sandbox.stage_rows(sample_database(), analyzer.parse(text))


@st.cache_data(show_spinner="Running the query before and after", max_entries=100)
def compare(text: str):
    tree = analyzer.parse(text)
    new = analyzer.rewrite(tree)
    indexes = [x[:2] for x in analyzer.suggest_indexes(new, sandbox.SCHEMA)]
    image = sample_database()
    try:
        before = sandbox.measure(image, tree)
    except sandbox.SandboxError as e:
        before = {"error": str(e)}
    try:
        after = sandbox.measure(image, new, indexes)
    except sandbox.SandboxError as e:
        after = {"error": str(e)}
    return before, after


def board_stages(tree, issues, runnable) -> list:
    """One stack for each part of the main SELECT."""
    if not isinstance(tree, exp.Select):
        return [{"name": tree.key.upper(), "rows": None, "level": issues[0].level if issues else ""}]
    names = ["FROM"] if analyzer.arg(tree, "from") else []
    names += [f"JOIN {i}" for i, _ in enumerate(tree.args.get("joins") or [], 1)]
    names += [n for n, k in (("WHERE", "where"), ("GROUP BY", "group"), ("HAVING", "having")) if tree.args.get(k)]
    names.append("RESULT")
    counts = stage_counts(analyzer.sql(tree)) if runnable else {}
    level = dict.fromkeys(names, "")
    for i in issues:
        place = i.stage if i.stage in level else "RESULT"
        level[place] = max(level[place], i.level, key=RANK.get)
    return [{"name": n, "rows": counts.get(n), "level": level[n]} for n in names]


def load(text: str):
    st.session_state.editor = text
    st.session_state.query = text


def load_example():
    if st.session_state.example:
        load(EXAMPLES[st.session_state.example])


def analyze():
    st.session_state.query = st.session_state.editor


if "query" not in st.session_state:
    load(next(iter(EXAMPLES.values())))
    st.session_state.history = []
st.session_state.setdefault("editor", st.session_state.query)  # Streamlit forgets it on the other page

panel, board = st.columns([1, 1.7], gap="large")
with panel:
    st.title("Analyze")
    st.write(tr("Paste a MySQL query. See what it does, why it is slow, and how to make it faster.", lang))
    st.selectbox(tr("Example", lang), list(EXAMPLES), key="example", on_change=load_example)
    st.text_area(tr("Your query", lang), key="editor", height=270, max_chars=5000)
    st.button(tr("Analyze query", lang), type="primary", icon=":material/search:", on_click=analyze)

query = st.session_state.query
try:
    tree = analyzer.parse(query)
except analyzer.QueryError as e:
    board.error(f"{tr(str(e), lang)}")
    st.stop()

history = st.session_state.history
if not history or history[0]["query"] != query:
    history[:] = [h for h in history if h["query"] != query]
    history.insert(0, {"query": query, "time": datetime.now().strftime("%H:%M:%S")})
    del history[20:]

issues = analyzer.find_issues(tree)
new = analyzer.rewrite(tree)
indexes = analyzer.suggest_indexes(new, sandbox.SCHEMA)
reason = sandbox.can_run(tree)

with board:
    look = st.segmented_control("View", ["Row counts", "Step by step"], default="Row counts",
                                required=True, label_visibility="collapsed")
    if look == "Step by step":
        try:
            st.iframe(flow.build_html(flow.build_flow(tiny_database(), tree, lang)), height=600)
            st.caption(tr("This view runs your query on tiny tables with 5 to 10 rows.", lang))
        except ValueError as e:  # NoFlow and SandboxError
            st.info(f"{tr(str(e), lang)} {tr('Use the row counts view for this query.', lang)}")
    else:
        stages = board_stages(tree, issues, reason is None)
        st.iframe(board3d.build_html(stages), height=560)
        if reason is None:
            st.caption(tr("Each stack is one part of the query. A taller stack means more rows are left, on a log scale. "
                          "The counts come from the sample database.", lang))
        else:
            st.caption(f"{tr('Each stack is one part of the query. There are no row counts.', lang)} {tr(reason, lang)}")

explain_tab, problem_tab, index_tab, compare_tab, history_tab = st.tabs(
    ["Explanation", f"Problems ({len(issues)})", f"Indexes ({len(indexes)})", "Before and after", "History"])

with explain_tab:
    for n, (part, text) in enumerate(analyzer.explain(tree, lang, sandbox.SCHEMA), 1):
        st.markdown(f"{n}. **{part}:** {text}")
    st.caption(tr("This is the logical order. The database can choose a different order to work faster.", lang))

with problem_tab:
    if not issues:
        st.success(tr("No common problem found.", lang))
    for i in issues:
        with st.container(border=True):
            st.markdown(f"{SHOWN[i.level]} **{tr(i.title, lang)}**")
            st.write(tr(i.why, lang))
            st.markdown(f"**{tr('Fix:', lang)}** {tr(i.fix, lang)}")

with index_tab:
    if indexes:
        st.code("\n".join(analyzer.index_sql(t, c) for t, c, _ in indexes), language="sql")
        for table, cols, why in indexes:
            st.markdown(f"- `{table} ({', '.join(cols)})` {tr(why, lang)}.")
        st.caption(tr("Check your existing indexes first. Each extra index makes INSERT and UPDATE a little slower.", lang))
    else:
        st.write(tr("No index to suggest for this query.", lang))

with compare_tab:
    left, right = st.columns(2, gap="large")
    left.markdown(tr("**Before**", lang))
    left.code(tree.sql(dialect="mysql", pretty=True), language="sql")
    right.markdown(tr("**After**", lang))
    right.code(new.sql(dialect="mysql", pretty=True), language="sql")
    if analyzer.sql(new) == analyzer.sql(tree):
        st.caption(tr("The query text stays the same.", lang)
                   + (" " + tr("Only the suggested indexes are added.", lang) if indexes else ""))
    if reason:
        st.info(f"{tr(reason, lang)} The tables are: {', '.join(sandbox.SCHEMA)}.")
    else:
        before, after = compare(query)
        for col, run in ((left, before), (right, after)):
            if "error" in run:
                col.warning(tr(run["error"], lang))
                continue
            col.metric(tr("Time on the sample database", lang), f"{run['ms']:.2f} ms")
            col.markdown(tr("How the database reads it:", lang))
            col.code("\n".join(run["plan"]) or "No table is read.", language=None, wrap_lines=True)
        if "error" not in before and "error" not in after:
            ratio = before["ms"] / max(after["ms"], 0.001)
            if before["rows"] != after["rows"]:
                st.error(tr("The two versions returned a different number of rows. Do not use the new version.", lang))
            elif ratio >= 1.2:
                st.success(tr(f"About {ratio:.1f} times faster, with the same number of rows ({after['rows']:,}).", lang))
            elif ratio <= 0.8:
                st.warning(tr("The new version is slower on this data. Do not add these indexes without a test.", lang))
            else:
                st.info(tr("There is no clear difference on this data.", lang))
        rows = after if "error" not in after else before
        if "error" not in rows:
            st.markdown(tr("**First rows of the result**", lang))
            # Duplicate names are allowed in SQL but not in a table view
            names = [n if rows["columns"].count(n) == 1 else f"{n} ({i + 1})" for i, n in enumerate(rows["columns"])]
            st.dataframe(pd.DataFrame(rows["first"], columns=names), hide_index=True, width="stretch")
        st.caption(tr("The sample runs on SQLite with 60,000 orders, so times on your MySQL server will differ. "
                      "Use EXPLAIN there to confirm.", lang))

with history_tab:
    st.caption(tr("History stays until you close or reload this page.", lang))
    for n, h in enumerate(history):
        with st.container(border=True):
            st.code(h["query"], language="sql")
            st.button(tr("Open again", lang), key=f"open{n}", on_click=load, args=(h["query"],))
