# Rowzy

*Row + cozy: a friendly place to learn SQL.*

Learn SQL by watching rows move in 3D. Then paste your own MySQL query and see why it is slow and how to make it faster.

![Learn page](screenshot.png)

**Live demo:** add your Streamlit link here

## Learn SQL

- **3D player:** each row is a tile. WHERE throws rows off the table, JOIN puts tiles side by side, GROUP BY sorts them into groups
- **Real run order:** the numbers beside the query show that FROM runs first and SELECT runs late
- **Guess first:** click the rows that you think WHERE will remove, then press Next to check
- **Subqueries:** the inner query plays first, and its answer waits beside the table in pink. A subquery that depends on the outer row visits the rows one by one
- **10 lessons, 10 challenges:** SELECT, WHERE, AND and OR, ORDER BY, JOIN, LEFT JOIN, GROUP BY, HAVING, subquery, EXISTS
- **English and Tamil:** lessons, explanations, problems and the player
- **Your query in 3D:** the player shows your own answer, right or wrong

## Analyze a query

- **Explanation** in plain English, and a **syntax check** that shows the line
- **Problems** such as a function that blocks an index, a leading wildcard, or a join with no condition
- **Index suggestions** as ready `CREATE INDEX` lines
- **Before and after:** rewrites the query, adds the indexes, and measures both versions on 60,000 orders
- **Row counts in 3D** for each part of the query, and a **history** of 20 queries

## Run it

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Test it

```bash
pip install pytest
pytest
```

## How it works

| File | Job |
|---|---|
| `app.py`, `learn_page.py`, `analyze_page.py` | The screens |
| `analyzer.py` | Parses the query with sqlglot. Explains it, finds problems, suggests indexes |
| `flow.py` | Finds where each row is after each step, for the 3D player |
| `lessons.py` | The lessons, and the check for each challenge |
| `sandbox.py` | Builds the sample databases and runs SELECT queries on them |
| `tamil.py` | Tamil text for the screens |
| `board3d.py` | Builds the 3D row counts |

## Design decisions

- **Rules, not an AI API.** It is free, needs no key, and gives the same answer each time.
- **Suggestions are measured.** The app runs the query before and after, and says so if the new version is not faster.
- **Challenges compare results, not text.** Any correct query passes. A second, larger database catches answers that only fit the small one.
- **User queries are limited.** Only SELECT runs, on a private copy in memory, and it stops after 2 seconds.

## Limits

- The sample database is SQLite, so times on a MySQL server will differ. Use `EXPLAIN` there to confirm.
- Only queries on the sample tables can be measured: `customers`, `products`, `orders`, `order_items`.
- The app does not know your existing indexes.
- The 3D player does not show `UNION`, window functions, `WITH RECURSIVE` or `RIGHT JOIN`.
- For a subquery per row, the player shows at most 6 rows.
- Progress is lost when you reload the page.

## Font

Outfit and Noto Sans Tamil, under the SIL Open Font License (see `static`).

## Built with

Python, sqlglot, SQLite, Streamlit, Three.js
