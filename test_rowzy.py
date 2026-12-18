import pytest

import analyzer as a
import board3d
import flow
import lessons
import sandbox
import tamil


@pytest.fixture(scope="session")
def image():
    return sandbox.build()


def titles(query):
    return " | ".join(i.title for i in a.find_issues(a.parse(query)))


@pytest.mark.parametrize("bad", ["", "SELEC * FROM orders", "SELECT * FROM orders WHERE", "SELECT (1 FROM t", "SELECT id,, name FROM t", "SELECT id, FROM t",
                                 "DROP TABLE orders", "SELECT 1; SELECT 2"])
def test_invalid_input_is_rejected(bad):
    with pytest.raises(a.QueryError):
        a.parse(bad)


def test_explanation_follows_logical_order():
    steps = a.explain(a.parse("""SELECT city, COUNT(*) AS n FROM customers WHERE id > 5
                                 GROUP BY city HAVING COUNT(*) > 2 ORDER BY n DESC LIMIT 3"""))
    assert [s for s, _ in steps] == ["FROM", "WHERE", "GROUP BY", "HAVING", "SELECT", "ORDER BY", "LIMIT"]
    assert "`id` is more than `5`" in steps[1][1]


@pytest.mark.parametrize("query, expected", [
    ("SELECT * FROM orders WHERE id = 1", "SELECT *"),
    ("SELECT id FROM orders", "whole table"),
    ("SELECT id FROM orders WHERE YEAR(order_date) = 2026", "blocks the index"),
    ("SELECT id FROM customers WHERE name LIKE '%run%'", "wildcard"),
    ("SELECT o.id FROM orders o, customers c", "no condition"),
    ("SELECT id FROM orders WHERE status = 'paid' OR total > 5", "OR is used"),
    ("SELECT id FROM customers WHERE id NOT IN (SELECT customer_id FROM orders WHERE id < 5)", "NOT IN"),
    ("SELECT id FROM products ORDER BY RAND() LIMIT 1", "RAND"),
    ("SELECT id FROM orders ORDER BY id LIMIT 10 OFFSET 5000", "OFFSET"),
    ("SELECT c.id, (SELECT COUNT(*) FROM orders o WHERE o.customer_id = c.id) FROM customers c LIMIT 5", "once for each row"),
    ("DELETE FROM orders", "no WHERE"),
])
def test_each_problem_is_found(query, expected):
    assert expected in titles(query)


def test_good_queries_have_no_problems():
    assert titles("SELECT id FROM orders WHERE customer_id = 5") == ""
    assert titles("SELECT o.id FROM orders o, customers c WHERE o.customer_id = c.id AND c.id = 3") == ""
    assert titles("SELECT id FROM orders WHERE order_date > NOW()") == ""


def test_index_puts_equality_before_range():
    tree = a.parse("SELECT id FROM orders WHERE total > 500 AND status = 'paid'")
    assert a.suggest_indexes(tree)[0][:2] == ("orders", ["status", "total"])


def test_join_index_uses_foreign_key_not_id():
    tree = a.parse("SELECT c.name FROM customers c JOIN orders o ON o.customer_id = c.id")
    assert [x[:2] for x in a.suggest_indexes(tree)] == [("orders", ["customer_id"])]


def test_year_becomes_a_range():
    new = a.sql(a.rewrite(a.parse("SELECT id FROM orders WHERE YEAR(order_date) = 2026")))
    assert new == "SELECT id FROM orders WHERE order_date >= '2026-01-01' AND order_date < '2027-01-01'"


def test_rewrite_inside_or_keeps_the_meaning(image):
    tree = a.parse("SELECT id FROM orders WHERE status = 'refunded' OR YEAR(order_date) = 2025")
    assert sandbox.measure(image, tree)["rows"] == sandbox.measure(image, a.rewrite(tree))["rows"]


def test_suggestions_keep_the_result_and_use_the_index(image):
    tree = a.parse("SELECT id, total FROM orders WHERE YEAR(order_date) = 2026 AND status = 'refunded'")
    new = a.rewrite(tree)
    before = sandbox.measure(image, tree)
    after = sandbox.measure(image, new, [x[:2] for x in a.suggest_indexes(new)])
    assert before["rows"] == after["rows"] > 0
    assert "SCAN" in before["plan"][0] and "INDEX" in after["plan"][0]


def test_stage_rows(image):
    tree = a.parse("SELECT status, COUNT(*) FROM orders WHERE total > 100 GROUP BY status HAVING COUNT(*) > 1 LIMIT 2")
    c = sandbox.stage_rows(image, tree)
    assert c["FROM"] == 60_000 and c["FROM"] >= c["WHERE"] > 4 and c["GROUP BY"] == 4 and c["RESULT"] == 2


def test_slow_query_is_stopped(image):
    with pytest.raises(sandbox.SandboxError, match="too slow"):
        sandbox.measure(image, a.parse("SELECT COUNT(*) FROM orders a, orders b, orders c"))


def test_only_selects_on_known_tables_run():
    assert sandbox.can_run(a.parse("DELETE FROM orders"))
    assert "secrets" in sandbox.can_run(a.parse("SELECT * FROM secrets"))
    assert sandbox.can_run(a.parse("WITH x AS (SELECT id FROM orders) SELECT * FROM x")) is None


def test_board_escapes_html():
    html = board3d.build_html([{"name": "</script><script>alert(1)</script>", "rows": 1, "level": ""}])
    assert "alert(1)</script>" not in html


def test_join_index_is_used(image):
    tree = a.parse("SELECT c.id FROM customers c LEFT JOIN orders o ON o.customer_id = c.id WHERE o.id IS NULL")
    run = sandbox.measure(image, tree, [x[:2] for x in a.suggest_indexes(tree)])
    assert any("idx_orders_customer_id" in line for line in run["plan"])


def test_mysql_dates_run_on_the_sample(image):
    tree = a.parse("SELECT id FROM orders WHERE order_date >= DATE_SUB(NOW(), INTERVAL 30 DAY)")
    assert sandbox.measure(image, tree)["rows"] >= 0


@pytest.fixture(scope="session")
def tiny():
    return flow.build()


def frames(tiny, query):
    return [(f["part"], len(f["objects"])) for f in flow.build_flow(tiny, a.parse(query))["frames"]]


@pytest.mark.parametrize("lesson", lessons.LESSONS, ids=lambda x: x["title"])
def test_lesson_is_solvable_and_example_is_not_the_answer(lesson, tiny, image):
    assert lessons.check(lesson["answer"], lesson, tiny, image)[0]
    assert not lessons.check(lesson["query"], lesson, tiny, image)[0]
    assert frames(tiny, lesson["query"]) and frames(tiny, lesson["answer"])


def test_last_frame_is_the_real_result(tiny):
    query = """SELECT c.name n, SUM(o.total) t FROM orders o JOIN customers c ON c.id = o.customer_id
               WHERE YEAR(o.order_date) = 2026 GROUP BY n HAVING t > 1000 ORDER BY 2 DESC LIMIT 2"""
    data = flow.build_flow(tiny, a.parse(query))
    assert [f["part"] for f in data["frames"]] == ["FROM", "JOIN 1", "WHERE", "GROUP BY", "HAVING", "SELECT",
                                                  "ORDER BY", "LIMIT"]
    assert [tuple(o["out"]) for o in data["frames"][-1]["objects"]] == sandbox.result(tiny, a.parse(query))[1]


def test_left_join_keeps_the_customer_without_orders(tiny):
    data = flow.build_flow(tiny, a.parse("SELECT c.name, o.id FROM customers c LEFT JOIN orders o ON o.customer_id = c.id"))
    assert [o["segs"][1] for o in data["frames"][1]["objects"]].count(None) == 1


@pytest.mark.parametrize("query", ["SELECT * FROM orders, customers", "SELECT id FROM orders WHERE total > (SELECT total FROM orders)",
                                   "SELECT 1", "DELETE FROM orders", "SELECT id, ROW_NUMBER() OVER (ORDER BY id) FROM orders"])
def test_player_refuses_what_it_cannot_show(tiny, query):
    with pytest.raises(ValueError):
        flow.build_flow(tiny, a.parse(query))


def test_wrong_order_gets_a_useful_message(tiny, image):
    lesson = next(x for x in lessons.LESSONS if x["title"].startswith("ORDER"))
    ok, message = lessons.check("SELECT name, price FROM products WHERE price < 500 ORDER BY price DESC", lesson, tiny, image)
    assert not ok and "order" in message


def test_hard_coded_answer_fails_on_the_larger_database(tiny, image):
    lesson = next(x for x in lessons.LESSONS if x["title"] == "WHERE")
    ok, message = lessons.check("SELECT id, total FROM orders WHERE id IN (2, 6)", lesson, tiny, image)
    assert not ok and "larger" in message


SUBQUERIES = [
    "SELECT id, total FROM orders WHERE total > (SELECT AVG(total) FROM orders)",
    "SELECT name FROM customers WHERE id IN (SELECT DISTINCT customer_id FROM orders WHERE status = 'cancelled')",
    "SELECT name FROM customers WHERE id NOT IN (SELECT customer_id FROM orders WHERE total > 99999)",
    "SELECT name FROM customers WHERE id IN (SELECT customer_id FROM orders WHERE total > (SELECT AVG(total) FROM orders))",
    "SELECT name FROM customers c WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.id)",
    "SELECT name FROM customers WHERE EXISTS (SELECT 1 FROM orders WHERE customer_id = customers.id AND status = 'pending')",
    "SELECT c.name, (SELECT SUM(o.total) FROM orders o WHERE o.customer_id = c.id) AS spent FROM customers c",
    "SELECT id FROM orders o WHERE total = (SELECT MAX(total) FROM orders WHERE customer_id = o.customer_id)",
    "SELECT t.status, t.n FROM (SELECT status, COUNT(*) AS n FROM orders GROUP BY status) t WHERE t.n > 2",
    "WITH x AS (SELECT customer_id, SUM(total) s FROM orders GROUP BY customer_id) "
    "SELECT c.name, x.s FROM x JOIN customers c ON c.id = x.customer_id ORDER BY x.s DESC LIMIT 2",
    "SELECT DISTINCT city FROM customers ORDER BY city DESC LIMIT 2",
]


@pytest.mark.parametrize("lang", ["en", "ta"])
@pytest.mark.parametrize("query", SUBQUERIES)
def test_player_ends_with_the_real_result(tiny, query, lang):
    tree = a.parse(query)
    data = flow.build_flow(tiny, tree, lang)
    got, want = [tuple(o["out"]) for o in data["frames"][-1]["objects"]], sandbox.result(tiny, tree)[1]
    assert got == want if tree.args.get("order") else sorted(map(repr, got)) == sorted(map(repr, want))
    lines = {line for b in data["blocks"] for line, _ in b["lines"]}
    assert {f["line"] for f in data["frames"]} == lines


def test_inner_query_plays_first_and_its_answer_is_shown(tiny):
    f = flow.build_flow(tiny, a.parse(SUBQUERIES[0]))["frames"]
    assert [x["act"] for x in f] == [0, 0, 1, 1, 1]
    assert f[0]["side"] == [] and f[-1]["side"][0]["rows"] == [(4120.0,)]


def test_dependent_subquery_visits_each_row(tiny):
    f = flow.build_flow(tiny, a.parse(SUBQUERIES[4]))["frames"]
    visits = [x for x in f if x.get("focus")]
    assert [len(x["mine"]["rows"]) for x in visits] == [4, 3, 2, 1, 0]


def test_explanation_tells_how_often_a_subquery_runs():
    assert "runs once" in a.explain(a.parse(SUBQUERIES[0]), "en", sandbox.SCHEMA)[0][1]
    assert "each row" in a.explain(a.parse(SUBQUERIES[5]), "en", sandbox.SCHEMA)[0][1]


def test_every_problem_has_a_tamil_text():
    for query in ["SELECT * FROM orders", "SELECT id FROM orders WHERE YEAR(order_date) = 2026", "DELETE FROM orders",
                  "SELECT id FROM customers WHERE name LIKE '%a'", "SELECT o.id FROM orders o, customers c",
                  "SELECT id FROM orders WHERE status = 'a' OR total > 5", "SELECT id FROM products ORDER BY RAND() LIMIT 1",
                  "SELECT id FROM customers WHERE id NOT IN (SELECT customer_id FROM orders)",
                  "SELECT id FROM orders LIMIT 5 OFFSET 5000",
                  "SELECT (SELECT COUNT(*) FROM orders o WHERE o.customer_id = c.id) FROM customers c LIMIT 5"]:
        for i in a.find_issues(a.parse(query)):
            for text in (i.title, i.why, i.fix):
                assert tamil.tr(text, "ta") != text
