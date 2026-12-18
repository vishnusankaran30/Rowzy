"""Runs SELECT queries on a sample shop database. Every run gets its own copy in memory."""
import logging
import random
import sqlite3
import statistics
import time
from contextlib import contextmanager
from datetime import date, timedelta

from sqlglot import exp

from analyzer import arg, index_sql

logging.getLogger("sqlglot").setLevel(logging.ERROR)

SCHEMA = {
    "customers": ["id", "name", "email", "city", "created_at"],
    "products": ["id", "name", "category", "price"],
    "orders": ["id", "customer_id", "status", "total", "order_date"],
    "order_items": ["id", "order_id", "product_id", "quantity", "price"],
}
ROWS = {"customers": 5_000, "products": 500, "orders": 60_000, "order_items": 120_000}
NUMBERS = {"total", "price", "quantity"}
# Without these, a right answer with EXISTS is too slow on the large database
LINKS = [("orders", ["customer_id"]), ("order_items", ["order_id"]), ("order_items", ["product_id"])]
TIME_LIMIT = 2.0  # seconds for one run


class SandboxError(ValueError):
    pass


def create_tables(db):
    for table, cols in SCHEMA.items():
        # Types matter: SQLite does not use an index when the two sides of a JOIN have different types
        typed = [f"{c} {'INTEGER' if c.endswith('_id') or c in NUMBERS else 'TEXT'}" for c in cols[1:]]
        db.execute(f"CREATE TABLE {table} (id INTEGER PRIMARY KEY, {', '.join(typed)})")


def build() -> bytes:
    """Create the sample data. A fixed seed gives the same data each time."""
    r, start = random.Random(7), date(2024, 1, 1)
    day = lambda: str(start + timedelta(days=r.randrange(1080)))
    cities = ["Chennai", "Madurai", "Coimbatore", "Salem", "Trichy", "Erode", "Vellore"]
    names = ["Arun", "Priya", "Karthik", "Divya", "Suresh", "Meena", "Vijay", "Lakshmi"]
    db = sqlite3.connect(":memory:")
    create_tables(db)
    data = {
        "customers": lambda i: (i, f"{r.choice(names)} {i}", f"user{i}@example.com", r.choice(cities), day()),
        "products": lambda i: (i, f"Product {i}", r.choice(["Books", "Toys", "Phones", "Shoes"]), r.randrange(50, 5000)),
        "orders": lambda i: (i, r.randint(1, 5_000), r.choices(["paid", "pending", "cancelled", "refunded"],
                                                              [80, 12, 6, 2])[0], r.randrange(100, 20_000), day()),
        "order_items": lambda i: (i, r.randint(1, 60_000), r.randint(1, 500), r.randint(1, 5), r.randrange(50, 5000)),
    }
    for table, make in data.items():
        marks = ",".join("?" * len(SCHEMA[table]))
        db.executemany(f"INSERT INTO {table} VALUES ({marks})", (make(i) for i in range(1, ROWS[table] + 1)))
    db.commit()
    return db.serialize()


def can_run(tree) -> str | None:
    """Return the reason why a query cannot run here, or None."""
    if not isinstance(tree, (exp.Select, exp.SetOperation)):
        return "Only SELECT queries run on the sample database."
    ctes = {c.alias for c in tree.find_all(exp.CTE)}
    other = sorted({t.name for t in tree.find_all(exp.Table)} - set(SCHEMA) - ctes)
    if other:
        return f"The sample database does not have this table: {', '.join(other)}."
    return None


def to_sqlite(tree) -> str:
    parts = {exp.Year: "%Y", exp.Month: "%m", exp.Day: "%d"}

    def change(node):
        if isinstance(node, exp.Anonymous) and node.name.upper() == "NOW" or isinstance(node, exp.CurrentTimestamp):
            return exp.CurrentDate()  # the sample data has dates without a time
        fmt = parts.get(type(node))
        if not fmt:
            return node
        return exp.cast(exp.Anonymous(this="strftime", expressions=[exp.Literal.string(fmt), node.this]), "INTEGER")

    return tree.copy().transform(change).sql(dialect="sqlite")


def _allow(action, *_):
    ok = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}
    return sqlite3.SQLITE_OK if action in ok else sqlite3.SQLITE_DENY


@contextmanager
def database(image: bytes, indexes=()):
    db = sqlite3.connect(":memory:")
    try:
        db.deserialize(image)
        for table, cols in indexes:
            if set(cols) <= set(SCHEMA.get(table, ())):
                db.execute(index_sql(table, cols))
        db.execute("ANALYZE")
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)
        yield db
    finally:
        db.close()


def _run(db, text: str, limit=TIME_LIMIT, keep=10):
    """Return (row count, first rows, column names, milliseconds)."""
    start = time.perf_counter()
    db.set_progress_handler(lambda: time.perf_counter() - start > limit, 10_000)
    try:
        cur = db.execute(text)
        first = cur.fetchmany(keep)
        count = len(first) + sum(1 for _ in cur)
    except sqlite3.OperationalError as e:
        if "interrupted" in str(e):
            raise SandboxError(f"Stopped after {limit:g} seconds, because the query is too slow.") from e
        raise SandboxError(f"The sample database could not run it: {e}") from e
    except sqlite3.Error as e:
        raise SandboxError(f"The sample database could not run it: {e}") from e
    finally:
        db.set_progress_handler(None, 0)
    return count, first, [d[0] for d in cur.description], (time.perf_counter() - start) * 1000


def fetch(db, text: str, most: int):
    """Return (column names, rows). Raise an error if there are more rows than allowed."""
    count, first, names, _ = _run(db, text, keep=most)
    if count > most:
        raise SandboxError(f"The query makes {count:,} rows, and only {most} fit here.")
    return names, first


def result(image: bytes, tree, most: int = 100_000, indexes=()):
    with database(image, indexes) as db:
        db.set_authorizer(_allow)
        return fetch(db, to_sqlite(tree), most)


def measure(image: bytes, tree, indexes=()) -> dict:
    """Run a query and return its time, plan and result."""
    text = to_sqlite(tree)
    with database(image, indexes) as db:
        db.set_authorizer(None)
        try:
            plan = [row[3] for row in db.execute("EXPLAIN QUERY PLAN " + text)]
        except sqlite3.Error as e:
            raise SandboxError(f"The sample database could not run it: {e}") from e
        db.set_authorizer(_allow)
        count, first, names, ms = _run(db, text)
        times = [ms]
        while len(times) < 5 and sum(times) < 1500:
            times.append(_run(db, text)[3])
    return {"ms": statistics.median(times), "plan": plan, "rows": count, "first": first, "columns": names}


def stage_rows(image: bytes, select) -> dict:
    """Count the rows left after each part of a SELECT. None means it was too slow to count."""
    s, counts = select, {}
    with database(image) as db:
        db.set_authorizer(_allow)

        def count(query):
            try:
                return _run(db, f"SELECT COUNT(*) FROM ({to_sqlite(query)})", 0.8)[0:2][1][0][0]
            except SandboxError:
                return None

        def part(joins, *keep):
            q = s.copy()
            for key in ("where", "group", "having", "order", "limit", "offset", "distinct"):
                if key not in keep:
                    q.set(key, None)
            q.set("joins", (q.args.get("joins") or [])[:joins])
            if "group" not in keep:  # GROUP BY can use an alias from the SELECT list
                q.set("expressions", [exp.alias_(exp.Literal.number(1), "n")])
            return q

        n = len(s.args.get("joins") or [])
        if arg(s, "from"):
            counts["FROM"] = count(part(0))
        for i in range(1, n + 1):
            counts[f"JOIN {i}"] = count(part(i))
        if s.args.get("where"):
            counts["WHERE"] = count(part(n, "where"))
        if s.args.get("group"):
            counts["GROUP BY"] = count(part(n, "where", "group"))
        if s.args.get("having"):
            full = s.copy()
            for key in ("order", "limit", "offset"):
                full.set(key, None)
            counts["HAVING"] = count(full)
        counts["RESULT"] = count(s)
    return counts
