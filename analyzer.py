"""Reads a MySQL query and explains it. Uses rules on the parsed query, not an AI API."""
from dataclasses import dataclass
from datetime import date, timedelta

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

HIGH, MEDIUM, LOW = "High", "Medium", "Low"
RANGE = (exp.GT, exp.GTE, exp.LT, exp.LTE, exp.Between)
COMPARE = (exp.EQ, exp.NEQ, exp.GT, exp.GTE, exp.LT, exp.LTE)


class QueryError(ValueError):
    pass


@dataclass(frozen=True)
class Issue:
    level: str
    stage: str   # the part of the query it belongs to
    title: str
    why: str
    fix: str


def sql(node) -> str:
    return node.sql(dialect="mysql")


def parse(text: str) -> exp.Expression:
    if not text.strip().strip(";").strip():
        raise QueryError("Type a query first.")
    try:
        found = [s for s in sqlglot.parse(text, read="mysql") if s is not None]
    except SqlglotError as e:
        detail = (getattr(e, "errors", None) or [{}])[0]
        where = f"Line {detail['line']}, near \"{detail.get('highlight', '')}\": " if detail.get("line") else ""
        what = detail.get("description") or "this is not valid SQL."
        if "Unexpected token" in what:
            what = "this word is not expected here. Check the spelling and the order of the words."
        raise QueryError(where + what) from e
    tokens = sqlglot.tokenize(text, read="mysql")
    for a, b in zip(tokens, tokens[1:]):  # the parser accepts extra commas, but MySQL does not
        if a.text == "," and (b.text in (",", ")") or b.text.upper() in ("FROM", "WHERE")):
            raise QueryError(f"Line {a.line}: there is an extra comma before \"{b.text}\".")
    if len(found) != 1:
        raise QueryError("Enter one query at a time.")
    if not isinstance(found[0], (exp.Query, exp.Update, exp.Delete, exp.Insert)):
        raise QueryError("This is not a SELECT, INSERT, UPDATE or DELETE query. Check the first word.")
    return found[0]


# ---------- helpers ----------

def arg(node, name):
    """Some sqlglot versions store 'from' and 'with' with a trailing underscore."""
    return node.args.get(name) or node.args.get(name + "_")


def own(root, *types):
    """Find nodes inside root, but do not go into subqueries."""
    if root is None:
        return []
    return [n for n in root.walk(prune=lambda n: n is not root and isinstance(n, exp.Query))
            if isinstance(n, types)]


def sources(select) -> dict:
    """Map each table alias to its table name. Subqueries map to None."""
    items = [arg(select, "from").this] if arg(select, "from") else []
    items += [j.this for j in select.args.get("joins") or []]
    ctes = {c.alias for c in select.root().find_all(exp.CTE)}
    return {i.alias_or_name: i.name if isinstance(i, exp.Table) and i.name not in ctes else None
            for i in items}


def table_of(col, tables: dict, schema: dict):
    if col.table:
        return tables.get(col.table)
    if len(tables) == 1:
        return next(iter(tables.values()))
    owners = [t for t in tables.values() if t and col.name in schema.get(t, ())]
    return owners[0] if len(owners) == 1 else None


def conditions(where) -> list:
    """Split a AND b AND c into parts."""
    if where is None:
        return []
    node = where.this.unnest()
    return [c.unnest() for c in node.flatten()] if isinstance(node, exp.And) else [node]


def column_side(cond):
    """Return the column if the condition compares a bare column with a value."""
    if isinstance(cond, (exp.Between, exp.In, exp.Like)):
        return cond.this if isinstance(cond.this, exp.Column) else None
    if isinstance(cond, (exp.EQ, exp.GT, exp.GTE, exp.LT, exp.LTE)):
        for a, b in ((cond.this, cond.expression), (cond.expression, cond.this)):
            if isinstance(a, exp.Column) and not own(b, exp.Column):
                return a
    return None


def leading_wildcard(cond) -> bool:
    return (isinstance(cond, exp.Like) and isinstance(cond.expression, exp.Literal)
            and cond.expression.name[:1] in ("%", "_"))


# ---------- subqueries ----------

def direct_subqueries(s) -> list:
    """Subqueries in SELECT, FROM, JOIN, WHERE and HAVING. WITH is handled on its own."""
    found = []

    def visit(node):
        for child in node.iter_expressions():
            if isinstance(child, exp.With):
                continue
            if isinstance(child, (exp.Select, exp.SetOperation)):
                found.append(child)
            else:
                visit(child)

    visit(s)
    return found


def outer_columns(q, s, schema: dict | None = None) -> list:
    """Columns inside subquery q that belong to the outer query s."""
    schema, outer, found = schema or {}, sources(s), []
    for c in q.find_all(exp.Column):
        inner, node = {}, c
        while node is not q and node.parent is not None:
            node = node.parent
            if isinstance(node, exp.Select):
                inner |= sources(node)
        if c.table:
            if c.table in outer and c.table not in inner:
                found.append(c)
        elif inner and all(t in schema for t in inner.values()):
            if not any(c.name in schema[t] for t in inner.values()) \
                    and any(c.name in schema.get(t, ()) for t in outer.values()):
                found.append(c)
    return found


# ---------- explanation ----------

TEXT = {
    "en": {
        "and": " and ", "or": " or ", exp.EQ: "{a} is {b}", exp.NEQ: "{a} is not {b}", exp.GT: "{a} is more than {b}",
        exp.GTE: "{a} is at least {b}", exp.LT: "{a} is less than {b}", exp.LTE: "{a} is at most {b}",
        "between": "{a} is from {b} to {c}", "in": "{a} is one of {b}", "not in": "{a} is not one of {b}",
        "in sub": "{a} is in the list that a subquery returns", "not in sub": "{a} is not in the list that a subquery returns",
        "is": "{a} is {b}", "is not": "{a} is not {b}", "like": "{a} matches the pattern {b}",
        "not like": "{a} does not match the pattern {b}", "exists": "a subquery finds a matching row",
        "not exists": "a subquery finds no matching row", "answer": "the result of a subquery",
        "the subquery": "the subquery {a}", "a subquery": "a subquery",
        "FROM": "Start with {t}.", "join on": "Add {t}, where {c}.", "join using": "Add {t}, where {c} is the same.",
        "join": "Add {t}.", "left": " Rows with no match in {t} stay, with empty values.",
        "right": " All rows of {t} stay, even with no match.", "drop": " Rows with no match are dropped.",
        "WHERE": "Keep only the rows where {c}.", "GROUP BY": "Combine the rows that have the same {c} into one group.",
        "HAVING": "Keep only the groups where {c}.", "all": "all columns", "as": "{a} as {b}", "SELECT": "Return {c}.",
        "distinct": "Remove repeated rows.", "keep": "Keep repeated rows.", "high": "{a} (highest first)",
        "low": "{a} (lowest first)", "ORDER BY": "Sort by {c}.", "skip": "Skip {n} rows.", "take": "Return at most {n} rows.",
        "WITH": "First prepare a temporary result named {t}.", "COMBINE": "Put the results together.",
        "INSERT": "Add new rows to {t}.", "every": "every row", "target": "the rows where {c}",
        "DELETE": "Delete {c} from {t}.", "UPDATE": "In {t}, change {c}: {n}.",
        "once": "It runs once, before the main query, because it does not need the rows of the main query.",
        "each": "It runs again for each row of the main query, because it uses {c} from that row.",
    },
    "ta": {
        "and": " மற்றும் ", "or": " அல்லது ", exp.EQ: "{a} என்பது {b}", exp.NEQ: "{a} என்பது {b} அல்ல",
        exp.GT: "{a}, {b}-ஐ விட அதிகம்", exp.GTE: "{a} குறைந்தது {b}", exp.LT: "{a}, {b}-ஐ விட குறைவு",
        exp.LTE: "{a} அதிகபட்சம் {b}", "between": "{a}, {b} முதல் {c} வரை", "in": "{a} இவற்றில் ஒன்று: {b}",
        "not in": "{a} இவற்றில் இல்லை: {b}", "in sub": "{a}, subquery தரும் பட்டியலில் உள்ளது",
        "not in sub": "{a}, subquery தரும் பட்டியலில் இல்லை", "is": "{a} என்பது {b}", "is not": "{a} என்பது {b} அல்ல",
        "like": "{a}, {b} pattern-க்கு பொருந்தும்", "not like": "{a}, {b} pattern-க்கு பொருந்தாது",
        "exists": "subquery-ல் பொருந்தும் row கிடைக்கிறது", "not exists": "subquery-ல் பொருந்தும் row கிடைக்கவில்லை",
        "answer": "subquery தரும் விடை", "the subquery": "{a} என்ற subquery", "a subquery": "ஒரு subquery",
        "FROM": "{t}-ல் இருந்து தொடங்கு.", "join on": "{t}-ஐ சேர். பொருத்தம்: {c}.",
        "join using": "{t}-ஐ சேர். {c} ஒன்றாக இருக்க வேண்டும்.", "join": "{t}-ஐ சேர்.",
        "left": " {t}-ல் பொருத்தம் இல்லாத rows-ம் இருக்கும்; அந்த இடம் காலியாக (NULL) இருக்கும்.",
        "right": " பொருத்தம் இல்லாவிட்டாலும் {t}-ன் எல்லா rows-ம் இருக்கும்.", "drop": " பொருத்தம் இல்லாத rows நீக்கப்படும்.",
        "WHERE": "இந்த நிபந்தனைக்கு பொருந்தும் rows மட்டும் இருக்கும்: {c}.", "GROUP BY": "ஒரே {c} உள்ள rows-ஐ ஒரு குழுவாக சேர்.",
        "HAVING": "இந்த நிபந்தனைக்கு பொருந்தும் குழுக்கள் மட்டும் இருக்கும்: {c}.", "all": "எல்லா columns-ஐயும்",
        "as": "{a} ({b} என்ற பெயரில்)", "SELECT": "இவற்றை காட்டு: {c}.",
        "distinct": "ஒரே மாதிரியான rows-ஐ ஒரு முறை மட்டும் வை.", "keep": "ஒரே மாதிரியான rows-ம் இருக்கும்.",
        "high": "{a} (பெரியது முதலில்)", "low": "{a} (சிறியது முதலில்)", "ORDER BY": "இதன்படி வரிசைப்படுத்து: {c}.",
        "skip": "முதல் {n} rows-ஐ தவிர்.", "take": "அதிகபட்சம் {n} rows மட்டும் காட்டு.",
        "WITH": "முதலில் {t} என்ற தற்காலிக முடிவை தயார் செய்.", "COMBINE": "முடிவுகளை ஒன்றாக சேர்.",
        "INSERT": "{t}-ல் புதிய rows சேர்.", "every": "எல்லா rows", "target": "இந்த நிபந்தனைக்கு பொருந்தும் rows ({c})",
        "DELETE": "{t}-ல் இருந்து நீக்கு: {c}.", "UPDATE": "{t}-ல் {c} மாற்று: {n}.",
        "once": "இது main query-க்கு முன் ஒரு முறை மட்டும் ஓடும், ஏனெனில் main query-ன் rows இதற்கு தேவை இல்லை.",
        "each": "main query-ன் ஒவ்வொரு row-க்கும் இது மீண்டும் ஓடும், ஏனெனில் அந்த row-ல் உள்ள {c} இதற்கு தேவை.",
    },
}


def code(node) -> str:
    return f"`{sql(node)}`"


def words(node, lang="en") -> str:
    """One condition in plain words. Falls back to SQL for rare syntax."""
    t, node = TEXT[lang], node.unnest()
    for kind, joiner in ((exp.And, t["and"]), (exp.Or, t["or"])):
        if isinstance(node, kind):
            parts = []
            for p in node.flatten():
                p = p.unnest()
                text = words(p, lang)
                parts.append(f"({text})" if isinstance(p, exp.Connector) else text)
            return joiner.join(parts)

    def value(x):
        return t["answer"] if isinstance(x, exp.Query) else code(x)

    if type(node) in COMPARE:
        return t[type(node)].format(a=value(node.this), b=value(node.expression)).replace("விடை-ஐ", "விடையை")
    if isinstance(node, exp.Between):
        return t["between"].format(a=code(node.this), b=code(node.args["low"]), c=code(node.args["high"]))
    inner, no = (node.this.unnest(), "not ") if isinstance(node, exp.Not) else (node, "")
    if isinstance(inner, exp.In):
        if inner.args.get("query"):
            return t[no + "in sub"].format(a=code(inner.this))
        return t[no + "in"].format(a=code(inner.this), b=", ".join(code(e) for e in inner.expressions))
    if isinstance(inner, exp.Is):
        return t["is not" if no else "is"].format(a=code(inner.this), b=code(inner.expression))
    if isinstance(inner, exp.Like):
        return t[no + "like"].format(a=code(inner.this), b=code(inner.expression))
    if isinstance(inner, exp.Exists):
        return t[no + "exists"]
    return code(node)


def source_words(node, lang="en") -> str:
    if isinstance(node, exp.Table):
        return f"`{node.name}`"
    return TEXT[lang]["the subquery"].format(a=f"`{node.alias}`") if node.alias else TEXT[lang]["a subquery"]


def explain_select(s, lang="en") -> list:
    t, steps = TEXT[lang], []
    if arg(s, "from"):
        steps.append(("FROM", t["FROM"].format(t=source_words(arg(s, "from").this, lang))))
    for j in s.args.get("joins") or []:
        name, side = source_words(j.this, lang), (j.side or "").upper()
        on, using = j.args.get("on"), j.args.get("using")
        if on is not None:
            text = t["join on"].format(t=name, c=words(on, lang))
        elif using:
            text = t["join using"].format(t=name, c=", ".join(f"`{u.name}`" for u in using))
        else:
            text = t["join"].format(t=name)
        if side in ("LEFT", "RIGHT"):
            text += t[side.lower()].format(t=name)
        elif on is not None or using:
            text += t["drop"]
        steps.append(("JOIN", text))
    if s.args.get("where"):
        steps.append(("WHERE", t["WHERE"].format(c=words(s.args["where"].this, lang))))
    if s.args.get("group"):
        steps.append(("GROUP BY", t["GROUP BY"].format(c=", ".join(code(e) for e in s.args["group"].expressions))))
    if s.args.get("having"):
        steps.append(("HAVING", t["HAVING"].format(c=words(s.args["having"].this, lang))))

    def column(e):
        inner = e.this if isinstance(e, exp.Alias) else e
        text = t["answer"] if isinstance(inner, exp.Query) else code(inner)
        return t["as"].format(a=text, b=f"`{e.alias}`") if isinstance(e, exp.Alias) else text

    shown = t["all"] if any(isinstance(e, exp.Star) for e in s.expressions) else ", ".join(map(column, s.expressions))
    steps.append(("SELECT", t["SELECT"].format(c=shown) + (" " + t["distinct"] if s.args.get("distinct") else "")))
    if s.args.get("order"):
        keys = ", ".join(t["high" if o.args.get("desc") else "low"].format(a=code(o.this))
                         for o in s.args["order"].expressions)
        steps.append(("ORDER BY", t["ORDER BY"].format(c=keys)))
    if s.args.get("limit") or s.args.get("offset"):
        parts = [t[k].format(n=code(s.args[key].expression))
                 for k, key in (("skip", "offset"), ("take", "limit")) if s.args.get(key)]
        steps.append(("LIMIT", " ".join(parts)))
    return steps


def explain(tree, lang="en", schema=None, _count=None) -> list:
    """Return [(part, sentence)] in the order in which the database logically works."""
    t, steps, count = TEXT[lang], [], _count if _count is not None else [0]
    for cte in (arg(tree, "with").expressions if arg(tree, "with") else []):
        steps.append(("WITH", t["WITH"].format(t=f"`{cte.alias}`")))
        steps += [(f"{cte.alias}, {part}", text) for part, text in explain(cte.this, lang, schema, count)]
    if isinstance(tree, exp.SetOperation):
        for side in (tree.left, tree.right):
            steps += explain(side.unnest(), lang, schema, count)
        return steps + [("COMBINE", f"{t['COMBINE']} {t['distinct' if tree.args.get('distinct') else 'keep']}")]
    for q in direct_subqueries(tree):
        count[0] += 1
        name = f"Subquery {count[0]}"
        needs = outer_columns(q, tree, schema) if isinstance(tree, exp.Select) else []
        uses = ", ".join(dict.fromkeys(code(c) for c in needs))
        steps.append((name, t["each"].format(c=uses) if needs else t["once"]))
        steps += [(f"{name}, {part}" if not part.startswith("Subquery") else part, text)
                  for part, text in explain(q, lang, schema, count)]
    if isinstance(tree, exp.Select):
        return steps + explain_select(tree, lang)
    table = f"`{tree.find(exp.Table).name}`"
    if isinstance(tree, exp.Insert):
        return steps + [("INSERT", t["INSERT"].format(t=table))]
    where = tree.args.get("where")
    target = t["target"].format(c=words(where.this, lang)) if where else t["every"]
    if isinstance(tree, exp.Delete):
        return steps + [("DELETE", t["DELETE"].format(t=table, c=target))]
    return steps + [("UPDATE", t["UPDATE"].format(t=table, c=target, n=", ".join(code(e) for e in tree.expressions)))]


# ---------- problems ----------

def wrapped_column(cond):
    """Return the function that hides a column from its index, such as YEAR(order_date)."""
    if not isinstance(cond, (exp.EQ, exp.GT, exp.GTE, exp.LT, exp.LTE, exp.Between, exp.In, exp.Like)):
        return None
    for side in (cond.this, cond.args.get("expression")):
        if isinstance(side, (exp.Func, exp.Cast)) and own(side, exp.Column) and not side.find(exp.AggFunc):
            return side
    return None


def select_issues(s) -> list:
    out, joins, where = [], s.args.get("joins") or [], s.args.get("where")
    has_table = arg(s, "from") is not None
    if has_table and any(isinstance(e, exp.Star) or isinstance(e, exp.Column) and isinstance(e.this, exp.Star)
                         for e in s.expressions) and not isinstance(s.parent, exp.Exists):
        out.append(Issue(LOW, "SELECT", "SELECT * reads every column",
                         "The database reads and sends columns that you may not use.",
                         "List only the columns that you need."))
    if has_table and not where and not s.args.get("limit") and not joins and not s.args.get("group") \
            and not s.find(exp.AggFunc) and s.parent is None:
        out.append(Issue(MEDIUM, "FROM", "The query returns the whole table",
                         "There is no WHERE and no LIMIT, so it gets slower as the table grows.",
                         "Add a WHERE condition or a LIMIT."))
    for i, j in enumerate(joins, 1):
        linked = j.args.get("on") is not None or j.args.get("using") or (j.method or "").upper() == "NATURAL"
        if not linked and isinstance(j.this, exp.Table):
            name = j.this.alias_or_name
            others = set(sources(s)) - {name}
            linked = any(isinstance(c, exp.EQ) and name in (t := {x.table for x in own(c, exp.Column)}) and t & others
                         for c in conditions(where))
        if not linked:
            out.append(Issue(HIGH, f"JOIN {i}", f"{j.this.alias_or_name} is joined with no condition",
                             "Every row pairs with every other row. 1,000 x 1,000 rows become 1,000,000.",
                             "Add an ON condition."))
    for c in conditions(where):
        if f := wrapped_column(c):
            out.append(Issue(HIGH, "WHERE", f"{sql(f)} blocks the index",
                             "The function runs on every row, so a normal index on that column does not help.",
                             "Compare the column itself with a value or a range."))
    if where:
        for like in own(where, exp.Like):
            if leading_wildcard(like):
                out.append(Issue(HIGH, "WHERE", f"The pattern {sql(like.expression)} starts with a wildcard",
                                 "An index is sorted by first letter, so the database must check every row.",
                                 "Use a pattern such as 'abc%', or a FULLTEXT index."))
        for o in own(where, exp.Or):
            if not isinstance(o.parent, exp.Or) and len({c.name for c in own(o, exp.Column)}) > 1:
                out.append(Issue(MEDIUM, "WHERE", "OR is used on different columns",
                                 "One index cannot cover both sides, so the database may read the full table.",
                                 "Index each column, or use two queries with UNION."))
        for n in own(where, exp.Not):
            if isinstance(n.this.unnest(), exp.In) and n.this.unnest().args.get("query"):
                out.append(Issue(MEDIUM, "WHERE", "NOT IN is used with a subquery",
                                 "If the subquery returns even one NULL, the result is empty.",
                                 "Use NOT EXISTS."))
    if s.args.get("order") and s.args["order"].find(exp.Rand):
        out.append(Issue(HIGH, "ORDER BY", "ORDER BY RAND() sorts every row",
                         "The database makes a random number for each row and then sorts them all.",
                         "Pick random ids in your application code."))
    offset = s.args.get("offset")
    if offset and offset.expression.name.isdigit() and int(offset.expression.name) >= 1000:
        out.append(Issue(MEDIUM, "LIMIT", f"OFFSET {offset.expression.name} reads rows and throws them away",
                         "Each later page is slower than the one before it.",
                         "Remember the last id and use WHERE id > last_id."))
    outer = {name for name in sources(s) if name}
    for e in s.expressions:
        for q in e.find_all(exp.Select):
            if any(c.table in outer and c.table not in sources(q) for c in q.find_all(exp.Column)):
                out.append(Issue(HIGH, "SELECT", "A subquery runs once for each row",
                                 "The subquery uses a value from the outer row, so it repeats.",
                                 "Use a JOIN with GROUP BY."))
                break
    return out


def find_issues(tree) -> list:
    out = []
    if isinstance(tree, (exp.Update, exp.Delete)) and not tree.args.get("where"):
        out.append(Issue(HIGH, "WHERE", f"{tree.key.upper()} has no WHERE",
                         "It changes every row in the table.", "Add a WHERE condition before you run it."))
    for s in tree.find_all(exp.Select):
        out += select_issues(s)
    order = {HIGH: 0, MEDIUM: 1, LOW: 2}
    return sorted(dict.fromkeys(out), key=lambda i: order[i.level])


# ---------- improvements ----------

def rewrite(tree):
    """Change YEAR(col) = 2026 and DATE(col) = '2026-01-31' to ranges. Return a new tree."""
    def change(node):
        if not isinstance(node, exp.EQ) or not isinstance(node.expression, exp.Literal):
            return node
        func, value = node.this, node.expression.name
        column = func.find(exp.Column) if isinstance(func, exp.Func) else None
        try:
            if isinstance(func, exp.Year):
                start, end = date(int(value), 1, 1), date(int(value) + 1, 1, 1)
            elif sql(func).upper().startswith("DATE("):
                start = date.fromisoformat(value)
                end = start + timedelta(days=1)
            else:
                return node
        except ValueError:
            return node
        if column is None:
            return node
        new = exp.and_(exp.GTE(this=column.copy(), expression=exp.Literal.string(str(start))),
                       exp.LT(this=column.copy(), expression=exp.Literal.string(str(end))))
        return new if isinstance(node.parent, (exp.And, exp.Where)) else exp.paren(new)

    return tree.copy().transform(change)


def suggest_indexes(tree, schema: dict | None = None) -> list:
    """Return [(table, columns, reason)]. Equality columns come first, then one range or sort column."""
    schema, found = schema or {}, {}
    blocks = list(tree.find_all(exp.Select)) or [tree]
    for s in blocks:
        if isinstance(s, exp.Select):
            tables = sources(s)
        else:
            t = s.find(exp.Table)
            tables = {t.alias_or_name: t.name}
        equal, ranges = {}, {}
        for c in conditions(s.args.get("where")):
            col = column_side(c)
            if col is None or leading_wildcard(c) or not (t := table_of(col, tables, schema)):
                continue
            kind = equal if isinstance(c, (exp.EQ, exp.In)) else ranges if isinstance(c, RANGE + (exp.Like,)) else None
            if kind is not None and col.name not in kind.setdefault(t, []):
                kind[t].append(col.name)
        for t in dict.fromkeys(list(equal) + list(ranges)):
            eq, rng = equal.get(t, []), ranges.get(t, [])
            cols, reason = eq + rng[:1], "finds the WHERE rows without reading the full table"
            order = s.args.get("order")
            if eq and not rng and order and not s.args.get("group") and len(tables) == 1:
                keys = [o.this for o in order.expressions]
                if len({bool(o.args.get("desc")) for o in order.expressions}) == 1 \
                        and all(isinstance(k, exp.Column) for k in keys):
                    cols += [k.name for k in keys if k.name not in cols]
                    reason += " and can avoid a separate sort"
            found.setdefault((t, tuple(cols)), reason)
        links = [c for j in s.args.get("joins") or [] for c in own(j.args.get("on"), exp.EQ)]
        links += [c for c in conditions(s.args.get("where")) if isinstance(c, exp.EQ)]
        for c in links:
            sides = (c.this, c.expression)
            if all(isinstance(x, exp.Column) for x in sides):
                for x in sides:
                    if t := table_of(x, tables, schema):
                        found.setdefault((t, (x.name,)), "finds the matching rows for the JOIN quickly")
    keep = []
    for (t, cols), reason in found.items():
        if cols[0].lower() == "id":
            continue  # normally the primary key, which is already an index
        if any(t == t2 and cols != c2 and c2[:len(cols)] == cols for t2, c2 in found):
            continue  # a longer index already covers this one
        keep.append((t, list(cols), reason))
    return keep


def index_sql(table: str, cols: list) -> str:
    return f"CREATE INDEX idx_{table}_{'_'.join(cols)} ON {table} ({', '.join(cols)});"
