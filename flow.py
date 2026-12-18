"""Follows each row of a tiny database through a SELECT, one step at a time, for the 3D player."""
import json
import sqlite3
from functools import lru_cache
from pathlib import Path

from sqlglot import exp

import analyzer
import sandbox
from analyzer import arg, sql
from board3d import font_data

MAX_ROWS = 26
MAX_FRAMES = 60
BASIC = {"customers": ["id", "name", "city"], "products": ["id", "name", "category", "price"],
         "orders": ["id", "customer_id", "status", "total"], "order_items": ["id", "order_id", "product_id", "quantity"]}


class NoFlow(ValueError):
    """The query is valid, but the player cannot show it."""


def build() -> bytes:
    db = sqlite3.connect(":memory:")
    sandbox.create_tables(db)
    data = {
        "customers": [(1, "Arun", "arun@example.com", "Chennai", "2025-01-10"),
                      (2, "Priya", "priya@example.com", "Madurai", "2025-03-02"),
                      (3, "Karthik", "karthik@example.com", "Chennai", "2025-06-21"),
                      (4, "Divya", "divya@example.com", "Salem", "2025-09-14"),
                      (5, "Suresh", "suresh@example.com", "Trichy", "2026-02-05")],
        "products": [(1, "Notebook", "Books", 120), (2, "Novel", "Books", 450), (3, "Robot", "Toys", 1500),
                     (4, "Puzzle", "Toys", 600), (5, "Headphones", "Phones", 2200), (6, "Sneakers", "Shoes", 3400)],
        "orders": [(1, 1, "paid", 2500, "2025-11-03"), (2, 2, "pending", 800, "2025-12-11"),
                   (3, 1, "paid", 6200, "2026-01-08"), (4, 3, "cancelled", 1500, "2026-01-19"),
                   (5, 2, "paid", 9100, "2026-02-14"), (6, 1, "pending", 5400, "2026-03-02"),
                   (7, 4, "paid", 700, "2026-03-27"), (8, 3, "paid", 7300, "2026-05-16"),
                   (9, 2, "paid", 3100, "2026-06-30"), (10, 1, "cancelled", 4600, "2026-08-09")],
        "order_items": [(1, 1, 2, 2, 450), (2, 2, 4, 1, 600), (3, 3, 6, 1, 3400), (4, 4, 3, 1, 1500),
                        (5, 5, 5, 3, 2200), (6, 6, 5, 2, 2200), (7, 7, 1, 5, 120), (8, 8, 6, 2, 3400),
                        (9, 9, 3, 2, 1500), (10, 10, 5, 2, 2200)],
    }
    for table, rows in data.items():
        db.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * len(rows[0]))})", rows)
    db.commit()
    return db.serialize()


SAY = {
    "en": {"answer": " {v} is the answer of subquery {n}.", "list": " This list is the answer of subquery {n}.",
           "row": "Row {i} of {all}. Put {c} into the subquery.", "found": " It finds {k} matching row(s), so {e} is {b}.",
           "value": " The answer for this row is {v}.", "rows": " It returns {k} row(s).",
           "more": " The other {k} rows work in the same way.", True: "true", False: "false",
           "sub": "Subquery {n}: runs first", "each": "Subquery {n}: runs for each row", "main": "Main query", "with": "WITH {n}: runs first"},
    "ta": {"answer": " {v} என்பது subquery {n} தந்த விடை.", "list": " இந்த பட்டியல் subquery {n} தந்த விடை.",
           "row": "Row {i} / {all}. {c} என்று subquery-க்குள் வைக்கிறோம்.", "found": " பொருந்தும் rows: {k}. எனவே {e} {b}.",
           "value": " இந்த row-க்கு விடை {v}.", "rows": " கிடைத்த rows: {k}.",
           "more": " மீதி {k} rows-க்கும் இதே மாதிரி தான்.", True: "உண்மை (true)", False: "பொய் (false)",
           "sub": "Subquery {n}: முதலில் ஓடும்", "each": "Subquery {n}: ஒவ்வொரு row-க்கும் ஓடும்", "main": "Main query", "with": "WITH {n}: முதலில் ஓடும்"},
}
UI = {
    "en": {"next": "Next", "back": "Back", "play": "Play", "pause": "Pause", "row": "{n} row.", "rows": "{n} rows.",
           "group": "{n} group.", "groups": "{n} groups.",
           "guess": "Guess: click the rows that WHERE will remove, then press Next.",
           "marked": "{n} marked. Press Next to see if you are right.", "perfect": "Perfect. You found all {n}.",
           "found": "You found {n} of {all}.", "wrong": "{n} of your picks stayed."},
    "ta": {"next": "அடுத்து", "back": "பின்", "play": "ஓட்டு", "pause": "நிறுத்து", "row": "{n} row.", "rows": "{n} rows.",
           "group": "{n} குழு.", "groups": "{n} குழுக்கள்.",
           "guess": "ஊகி: WHERE நீக்கப்போகும் rows-ஐ click செய், பிறகு அடுத்து அழுத்து.",
           "marked": "{n} தேர்வு செய்தாய். சரியா என்று பார்க்க அடுத்து அழுத்து.", "perfect": "அருமை! {n} rows-ம் சரியாக கண்டுபிடித்தாய்.",
           "found": "{all}-ல் {n} கண்டுபிடித்தாய்.", "wrong": "நீ தேர்ந்ததில் {n} rows நீங்கவில்லை."},
}


def literal(value, short=False):
    """A Python value as SQL. The short form is for reading, not for running."""
    if value is None:
        return exp.null()
    if isinstance(value, str):
        return exp.Literal.string(value)
    if short and isinstance(value, float):
        value = int(value) if value.is_integer() else round(value, 2)
    return exp.Literal.number(repr(value))


def check(s):
    if not isinstance(s, exp.Select) or not arg(s, "from"):
        raise NoFlow("The player shows SELECT queries that read a table.")
    joins = s.args.get("joins") or []
    if s.find(exp.Window):
        raise NoFlow("The player cannot show window functions yet.")
    if any((j.side or "").upper() in ("RIGHT", "FULL") for j in joins):
        raise NoFlow("The player cannot show RIGHT JOIN yet. Swap the tables and use LEFT JOIN.")
    if any(analyzer.own(j.args.get("on"), exp.Query) for j in joins):
        raise NoFlow("The player cannot show a subquery in ON yet.")


def code_lines(s) -> list:
    """The query in the order people write it: [(part, text)]."""
    joins = s.args.get("joins") or []
    start = "SELECT DISTINCT " if s.args.get("distinct") else "SELECT "
    lines = [("SELECT", start + ", ".join(sql(e) for e in s.expressions)), ("FROM", sql(arg(s, "from")))]
    lines += [(f"JOIN {i}", sql(j)) for i, j in enumerate(joins, 1)]
    for part, key in (("WHERE", "where"), ("GROUP BY", "group"), ("HAVING", "having"), ("ORDER BY", "order")):
        if s.args.get(key):
            lines.append((part, sql(s.args[key])))
    if s.args.get("limit") or s.args.get("offset"):
        lines.append(("LIMIT", " ".join(sql(s.args[k]).strip() for k in ("limit", "offset") if s.args.get(k))))
    return [(part, " ".join(text.split())) for part, text in lines]


class Player:
    """Collects the frames. A subquery gets its own frames before the query that uses it."""

    def __init__(self, db, lang):
        self.db, self.lang, self.say = db, lang, SAY[lang]
        self.schema = dict(sandbox.SCHEMA)
        self.acts, self.blocks, self.frames, self.count = [], [], [], 0

    def fetch(self, tree):
        return sandbox.fetch(self.db, sandbox.to_sqlite(tree), MAX_ROWS)

    def number(self) -> int:
        self.count += 1
        return self.count

    def keep_as_table(self, q, name: str, title: str, table: str) -> None:
        """Play q, then store its rows as a small table that the outer query can read."""
        names, rows = self.play(q, title)
        if len(set(names)) != len(names):
            raise NoFlow("Give each column of the subquery its own name.")
        columns = ", ".join('"' + n.replace('"', '""') + '"' for n in names)
        self.db.set_authorizer(None)
        self.db.execute(f'CREATE TABLE "{table}" ({columns})')
        self.db.executemany(f'INSERT INTO "{table}" VALUES ({",".join("?" * len(names))})', rows)
        self.db.set_authorizer(sandbox._allow)
        self.schema[table] = names

    def play(self, s, title: str):
        """Add the frames of one SELECT. Return its column names and rows."""
        check(s)
        s = s.copy()
        if w := arg(s, "with"):
            if w.args.get("recursive"):
                raise NoFlow("The player cannot show WITH RECURSIVE yet.")
            for cte in w.expressions:
                if cte.alias in self.schema:
                    raise NoFlow(f"Use a new name in place of {cte.alias} after WITH.")
                if cte.args["alias"].args.get("columns"):
                    raise NoFlow("The player cannot show column names after WITH yet.")
                self.keep_as_table(cte.this, cte.alias, self.say["with"].format(n=cte.alias), cte.alias)
            s.set("with", None)
            s.set("with_", None)
        for item in [arg(s, "from"), *(s.args.get("joins") or [])]:
            if isinstance(item.this, exp.Subquery):
                alias, n = item.this.alias, self.number()
                if not alias:
                    raise NoFlow("Give the subquery in FROM a name, such as (SELECT ...) AS t.")
                table = alias
                while table in self.schema:
                    table += "_"
                self.keep_as_table(item.this.unnest(), alias, self.say["sub"].format(n=n), table)
                item.set("this", exp.alias_(exp.to_table(table), alias, table=True) if table != alias else exp.to_table(table))
            elif not isinstance(item.this, exp.Table):
                raise NoFlow("The player cannot show this kind of FROM yet.")

        # run: the real query. talk: for the sentences. show: for the code panel.
        run, talk, show = s, s.copy(), s.copy()
        queries = [analyzer.direct_subqueries(x) for x in (run, talk, show)]
        side, notes, each = [], {}, []
        for q, q_talk, q_show in zip(*queries):
            n = self.number()
            clause = q.find_ancestor(exp.Where, exp.Having)
            if clause is not None and clause.find_ancestor(exp.Select) is not run:
                clause = None
            part = {exp.Where: "WHERE", exp.Having: "HAVING"}.get(type(clause), "SELECT")
            needs = analyzer.outer_columns(q, run, self.schema)
            in_list = q.find_ancestor(exp.In) if q.parent and isinstance(q.parent.parent or q.parent, exp.In) else None
            exists = isinstance(q.parent, exp.Exists)
            if needs:
                if part == "HAVING":
                    raise NoFlow("The player cannot show this subquery in HAVING yet.")
                each.append({"n": n, "q": q, "part": part, "needs": needs, "exists": exists,
                             "not": exists and isinstance(q.parent.parent, exp.Not), "text": " ".join(sql(q).split())})
            else:
                names, rows = self.play(q, self.say["sub"].format(n=n))
                side.append({"title": f"Subquery {n}", "names": names, "rows": rows})
                if not exists and len(names) != 1:
                    raise NoFlow("This subquery must return one column.")
                if exists:
                    pass
                elif in_list is not None:
                    if rows:
                        values = list(dict.fromkeys(r[0] for r in rows))
                        for node, short in ((in_list, False), (q_talk.find_ancestor(exp.In), True)):
                            node.set("query", None)
                            node.set("expressions", [literal(v, short) for v in values])
                    notes[part] = notes.get(part, "") + self.say["list"].format(n=n)
                else:
                    if len(rows) > 1:
                        raise NoFlow(f"Subquery {n} returns {len(rows)} rows, but one value is needed here. Use IN.")
                    value = rows[0][0] if rows else None
                    self.swap(q, literal(value))
                    short = literal(value, True)
                    self.swap(q_talk, short)
                    notes[part] = notes.get(part, "") + self.say["answer"].format(v=f"`{short.sql()}`", n=n)
            self.swap(q_show, exp.var(f"subquery {n}" if exists else f"(subquery {n})"))
        return self.main(run, talk, show, title, side, notes, each)

    @staticmethod
    def swap(q, new):
        (q.parent if isinstance(q.parent, exp.Subquery) else q).replace(new)

    def main(self, s, talk, show, title, side, notes, each):
        act = len(self.acts)
        joins = s.args.get("joins") or []
        tables = [(x.this.alias_or_name, x.this.name) for x in [arg(s, "from"), *joins]]
        used = {c.name for c in s.find_all(exp.Column)}
        shown = [[c for c in self.schema[t] if t not in BASIC or c in BASIC[t] or c in used] for _, t in tables]
        aliases = {e.alias: e.this for e in s.expressions if isinstance(e, exp.Alias)}
        distinct = bool(s.args.get("distinct"))

        def real(e):
            """Change an alias or a position, as in GROUP BY 1, to the expression itself."""
            if isinstance(e, exp.Literal) and e.is_int and 0 < int(e.name) <= len(s.expressions):
                return s.expressions[int(e.name) - 1].unalias().copy()
            if isinstance(e, exp.Column) and not e.table and e.name in aliases:
                return aliases[e.name].copy()
            return e.copy()

        keys = [real(e) for e in s.args["group"].expressions] if s.args.get("group") else []
        grouped = bool(keys) or any(analyzer.own(e, exp.AggFunc) for e in s.expressions)
        if grouped and any(x["part"] == "SELECT" for x in each):
            raise NoFlow("The player cannot show a subquery per group yet.")
        talk.set("distinct", None)
        texts = iter(analyzer.explain_select(talk, self.lang))

        def query(columns, n_joins, *keep):
            q = s.copy()
            for k in ("where", "group", "having", "order", "limit", "offset", "distinct"):
                if k not in keep:
                    q.set(k, None)
            q.set("joins", (q.args.get("joins") or [])[:n_joins])
            q.set("expressions", columns)
            return self.fetch(q)

        def ids(n):
            return [exp.column("rowid", table=a) for a, _ in tables[:n]]

        def add(part, kind, objects, text=None, line=None, **more):
            if text is None:
                text = next(texts)[1] + notes.get(part, "")
            if len(self.frames) >= MAX_FRAMES:
                raise NoFlow("This query has too many steps for the player.")
            self.frames.append({"act": act, "part": part, "line": line or f"{act}:{part}", "kind": kind, "text": text,
                                "objects": objects, "side": side, **more})

        def rows(n, *keep):
            """Rows before SELECT: one tile for each table."""
            columns = [exp.column(c, table=tables[i][0], quoted=True) for i in range(n) for c in shown[i]]
            extra = [k.copy() for k in keys] if n == len(tables) else []
            _, found = query(ids(n) + columns + extra, n - 1, *keep)
            out = []
            for r in sorted(found, key=lambda r: [x or 0 for x in r[:n]]):
                at, segments = n, []
                for i in range(n):
                    values = r[at:at + len(shown[i])]
                    at += len(shown[i])
                    segments.append(None if r[i] is None else list(values))
                group = "g:" + json.dumps(r[at:]) if grouped and n == len(tables) else None
                out.append({"k": "r:" + "|".join(str(x or 0) for x in r[:n]), "segs": segments, "g": group,
                            "label": ", ".join(str(x) for x in r[at:]) or "all rows"})
            return out

        def visit(x, objects, *keep):
            """A subquery that depends on the outer row: one frame for each of the first rows."""
            names = list(dict.fromkeys(sql(c) for c in x["needs"]))
            first = {sql(c): c.copy() for c in x["needs"]}
            _, found = query(ids(len(tables)) + [first[c] for c in names], len(tables) - 1, *keep)
            values = {"r:" + "|".join(str(v or 0) for v in r[:len(tables)]): r[len(tables):] for r in found}
            count = len(objects) if len(objects) <= 6 else 4
            for i, o in enumerate(objects[:count], 1):
                now = dict(zip(names, values[o["k"]]))
                q = x["q"].copy()
                for c in list(q.find_all(exp.Column)):
                    if sql(c) in now and any(sql(c) == sql(y) for y in x["needs"]):
                        c.replace(literal(now[sql(c)]))
                if x["exists"] and isinstance(q, exp.Select) and not q.args.get("group") and arg(q, "from") \
                        and isinstance(arg(q, "from").this, exp.Table) and not any(e.find(exp.AggFunc) for e in q.expressions):
                    t = arg(q, "from").this  # show the rows that match, not the 1 of SELECT 1
                    if t.name in self.schema:
                        q.set("expressions", [exp.column(c, table=t.alias_or_name, quoted=True)
                                              for c in BASIC.get(t.name, self.schema[t.name])])
                head, got = self.fetch(q)
                text = self.say["row"].format(i=i, all=len(objects), c=", ".join(
                    f"`{c} = {literal(v, True).sql()}`" for c, v in now.items()))
                if x["exists"]:
                    text += self.say["found"].format(k=len(got), e="`NOT EXISTS`" if x["not"] else "`EXISTS`",
                                                     b=self.say[bool(got) != x["not"]])
                elif len(head) == 1 and len(got) <= 1:
                    text += self.say["value"].format(v=f"`{literal(got[0][0] if got else None, True).sql()}`")
                else:
                    text += self.say["rows"].format(k=len(got))
                if i == count < len(objects):
                    text += self.say["more"].format(k=len(objects) - count)
                add(f"SUBQUERY {x['n']}", "rows", objects, text, f"{act}:sub{x['n']}", focus=o["k"],
                    mine={"title": f"Subquery {x['n']}", "names": head, "rows": got[:6]})

        for n in range(1, len(tables) + 1):
            add("FROM" if n == 1 else f"JOIN {n - 1}", "rows", rows(n))
        before = self.frames[-1]["objects"]
        for x in each:
            if x["part"] == "WHERE":
                visit(x, before)
        if s.args.get("where"):
            before = rows(len(tables), "where")
            add("WHERE", "rows", before)
        if keys:
            add("GROUP BY", "groups", before)
        own_keys = keys if grouped else ids(len(tables))

        def output(*keep):
            """Final rows. The keys go last, so ORDER BY 1 still means the first column."""
            names, found = query([e.copy() for e in s.expressions] + [k.copy() for k in own_keys],
                                 len(joins), "where", "group", *keep)
            n = len(names) - len(own_keys)
            return names[:n], [{"k": "g:" + json.dumps(r[n:]) if grouped else "r:" + "|".join(str(x or 0) for x in r[n:]),
                                "out": list(r[:n])} for r in found]

        def unique(objects):
            seen = {}
            for o in objects:
                seen.setdefault(json.dumps(o["out"]), o)
            return list(seen.values())

        names, final = output("having")
        if s.args.get("having"):
            stay = {o["k"] for o in final}
            add("HAVING", "groups" if keys else "rows", [o for o in before if o["g"] in stay])
        for x in each:
            if x["part"] == "SELECT":
                visit(x, before, "where")
        place = {}
        for o in before:
            place.setdefault(o["g"] if grouped else o["k"], len(place))

        def in_place(objects):
            return sorted(objects, key=lambda o: place.get(o["k"], 0))

        last = in_place(final)
        add("SELECT", "out", last)
        if distinct:
            last = unique(last)
            add("DISTINCT", "out", last, analyzer.TEXT[self.lang]["distinct"], f"{act}:SELECT")
        if s.args.get("order"):
            last = output("having", "order")[1]
            if distinct:  # keep the same copies that stayed on the table
                kept = {json.dumps(o["out"]): o for o in self.frames[-1]["objects"]}
                last = [kept[json.dumps(o["out"])] for o in unique(last)]
            add("ORDER BY", "out", last)
        if s.args.get("limit") or s.args.get("offset"):
            if distinct:
                number = [s.args[k].expression if s.args.get(k) else None for k in ("offset", "limit")]
                if any(x is not None and not x.is_int for x in number):
                    raise NoFlow("Use plain numbers after LIMIT.")
                skip = int(number[0].name) if number[0] is not None else 0
                last = last[skip:skip + int(number[1].name) if number[1] is not None else None]
            else:
                last = output("having", "order", "limit", "offset")[1]
                last = last if s.args.get("order") else in_place(last)
            add("LIMIT", "out", last)
        self.acts.append({"names": names, "tables": [{"name": t, "columns": shown[i]} for i, (_, t) in enumerate(tables)]})
        self.blocks += [{"title": self.say["each"].format(n=x["n"]), "lines": [(f"{act}:sub{x['n']}", x["text"])]} for x in each]
        self.blocks.append({"title": title, "lines": [(f"{act}:{part}", text) for part, text in code_lines(show)]})
        return names, [tuple(o["out"]) for o in last]


def build_flow(image: bytes, s, lang="en") -> dict:
    """Return the code blocks and one frame for each step. Objects keep the same key while they move."""
    if not isinstance(s, exp.Select):
        raise NoFlow("The player shows SELECT queries that read a table.")
    if reason := sandbox.can_run(s):
        raise NoFlow(reason)
    with sandbox.database(image) as db:
        db.set_authorizer(sandbox._allow)
        p = Player(db, lang)
        p.play(s, SAY[lang]["main"])
    if len(p.blocks) == 1:
        p.blocks[0]["title"] = ""
    return {"lang": lang, "ui": UI[lang], "acts": p.acts, "blocks": p.blocks, "frames": p.frames}


@lru_cache
def _page(lang: str) -> str:
    here = Path(__file__).parent
    page = (here / "flow.html").read_text(encoding="utf-8")
    # The Tamil font goes in only when it is needed
    page = page.replace("__LANG__", lang).replace("__TAMIL__", font_data("NotoSansTamil.woff2") if lang == "ta" else "")
    return page.replace("__FONT__", font_data()).replace(
        "__SCRIPT__", (here / "flow.bundle.js").read_text(encoding="utf-8"))


def build_html(data: dict) -> str:
    # Escaping "<" stops text in a query from running as HTML or script.
    return _page(data["lang"]).replace("__DATA__", json.dumps(data).replace("<", "\\u003c"))
