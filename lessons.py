"""Lessons and the check for each challenge."""
import analyzer
import sandbox

LESSONS = [
    {"title": "SELECT",
     "ta": {"idea": 'Table என்பது rows-ன் பட்டியல். FROM எந்த table என்று தேர்ந்தெடுக்கும், SELECT எந்த columns வேண்டும் என்று தேர்ந்தெடுக்கும்.',
            "task": 'எல்லா products-ன் `name`, `price` காட்டு.',
            "hint": 'Table பெயர் `products`. SELECT-க்கு பிறகு இரண்டு column பெயர்களை எழுது.'},
     "idea": "A table is a list of rows. FROM picks the table, and SELECT picks the columns that you want to see.",
     "query": "SELECT name, city FROM customers",
     "task": "Show the `name` and `price` of every product.",
     "hint": "The table is `products`. Put the two column names after SELECT.",
     "answer": "SELECT name, price FROM products"},
    {"title": "WHERE",
     "ta": {"idea": 'WHERE ஒவ்வொரு row-ஐயும் சோதிக்கும். தோற்ற row, SELECT ஓடுவதற்கு முன்பே நீங்கிவிடும்.',
            "task": '`pending` status உள்ள orders-ன் `id`, `total` காட்டு.',
            "hint": "Text-க்கு quotes வேண்டும்: `status = 'pending'`."},
     "idea": "WHERE tests each row. A row that fails the test is gone before SELECT runs.",
     "query": "SELECT id, total FROM orders WHERE total > 5000",
     "task": "Show the `id` and `total` of the orders with the status `pending`.",
     "hint": "Text needs quotes: `status = 'pending'`.",
     "answer": "SELECT id, total FROM orders WHERE status = 'pending'"},
    {"title": "AND, OR",
     "ta": {"idea": 'AND என்றால் இரண்டு சோதனையிலும் வெல்ல வேண்டும். OR என்றால் ஒன்றில் வென்றால் போதும்.',
            "task": '`cancelled` ஆன orders, அல்லது total 1000-ஐ விட குறைவான orders, இவற்றின் `id` காட்டு.',
            "hint": 'இங்கே ஒரு சோதனை போதும், அதனால் OR பயன்படுத்து.'},
     "idea": "With AND, a row must pass both tests. With OR, one test is enough.",
     "query": "SELECT id, status, total FROM orders WHERE status = 'paid' AND total > 3000",
     "task": "Show the `id` of the orders that are `cancelled`, or that have a total below 1000.",
     "hint": "One test is enough here, so use OR.",
     "answer": "SELECT id FROM orders WHERE status = 'cancelled' OR total < 1000"},
    {"title": "ORDER BY, LIMIT",
     "ta": {"idea": 'ORDER BY rows-ஐ வரிசைப்படுத்தும். DESC பெரியதை முதலில் வைக்கும். LIMIT முதல் சில rows-ஐ மட்டும் வைக்கும்.',
            "task": 'விலை குறைந்த 2 products-ன் `name`, `price` காட்டு. மிகக் குறைந்தது முதலில் வர வேண்டும்.',
            "hint": 'DESC இல்லாவிட்டால் சிறிய மதிப்பு முதலில் வரும்.'},
     "idea": "ORDER BY sorts the rows. DESC puts the highest first. LIMIT keeps only the first few.",
     "query": "SELECT id, total FROM orders ORDER BY total DESC LIMIT 3",
     "task": "Show the `name` and `price` of the 2 cheapest products, the cheapest first.",
     "hint": "Without DESC, the lowest value comes first.",
     "answer": "SELECT name, price FROM products ORDER BY price LIMIT 2"},
    {"title": "JOIN",
     "ta": {"idea": 'Order-ல் customer_id மட்டும் தான் இருக்கும். JOIN அந்த id உள்ள customer-ஐ கண்டுபிடித்து இரண்டு rows-ஐயும் பக்கத்தில் வைக்கும்.',
            "task": '`paid` orders-ன் `id`, அந்த customer-ன் `city` காட்டு.',
            "hint": 'Example query-ல் இருந்து தொடங்கு, columns-ஐ மாற்று, ஒரு WHERE சேர்.'},
     "idea": "An order stores only a customer_id. JOIN finds the customer with that id and puts the two rows side by side.",
     "query": "SELECT o.id, c.name, o.total FROM orders o JOIN customers c ON c.id = o.customer_id",
     "task": "Show the order `id` and the customer's `city` for the `paid` orders.",
     "hint": "Start from the example query, change the columns, and add a WHERE.",
     "answer": "SELECT o.id, c.city FROM orders o JOIN customers c ON c.id = o.customer_id WHERE o.status = 'paid'"},
    {"title": "LEFT JOIN",
     "ta": {"idea": 'Order இல்லாத customer-ஐ JOIN நீக்கிவிடும். LEFT JOIN அவரை வைத்துக்கொண்டு, order இடத்தை காலியாக (NULL) விடும்.',
            "task": 'ஒரு order-ம் இல்லாத customers-ன் `name` காட்டு.',
            "hint": 'LEFT JOIN-க்கு பிறகு `o.id IS NULL` உள்ள rows-ஐ மட்டும் வை.'},
     "idea": "JOIN drops a customer who has no order. LEFT JOIN keeps that customer and leaves the order part empty (NULL).",
     "query": "SELECT c.name, o.total FROM customers c LEFT JOIN orders o ON o.customer_id = c.id",
     "task": "Show the `name` of each customer who has no order.",
     "hint": "After the LEFT JOIN, keep the rows where `o.id IS NULL`.",
     "answer": "SELECT c.name FROM customers c LEFT JOIN orders o ON o.customer_id = c.id WHERE o.id IS NULL"},
    {"title": "GROUP BY",
     "ta": {"idea": 'GROUP BY ஒரே மதிப்பு உள்ள rows-ஐ ஒரு குழுவாக சேர்க்கும். COUNT, SUM ஒவ்வொரு குழுவுக்கும் ஒரு விடை தரும்.',
            "task": 'ஒவ்வொரு `customer_id`, அதன் orders-ன் total கூட்டுத்தொகை காட்டு.',
            "hint": '`customer_id` படி group செய்து `SUM(total)` பயன்படுத்து.'},
     "idea": "GROUP BY puts rows with the same value in one group. COUNT and SUM then give one answer for each group.",
     "query": "SELECT status, COUNT(*) AS orders FROM orders GROUP BY status",
     "task": "Show each `customer_id` and the sum of its order totals.",
     "hint": "Group by `customer_id` and use `SUM(total)`.",
     "answer": "SELECT customer_id, SUM(total) FROM orders GROUP BY customer_id"},
    {"title": "HAVING",
     "ta": {"idea": 'WHERE குழுக்கள் உருவாகும் முன் ஒவ்வொரு row-ஐ சோதிக்கும். HAVING அதற்கு பிறகு குழுக்களை சோதிக்கும்.',
            "task": 'ஒவ்வொரு `status`, அதன் orders எண்ணிக்கை காட்டு. எண்ணிக்கை 2-ஐ விட அதிகமாக இருந்தால் மட்டும்.',
            "hint": '`status` படி group செய்து, HAVING-ல் `COUNT(*)`-ஐ சோதி.'},
     "idea": "WHERE tests single rows before the groups are made. HAVING tests the groups after that.",
     "query": "SELECT customer_id, COUNT(*) AS n FROM orders GROUP BY customer_id HAVING COUNT(*) >= 3",
     "task": "Show each `status` and its number of orders, only where that number is more than 2.",
     "hint": "Group by `status`, then test `COUNT(*)` in HAVING.",
     "answer": "SELECT status, COUNT(*) FROM orders GROUP BY status HAVING COUNT(*) > 2"},
    {"title": "Subquery",
     "ta": {"idea": "Subquery என்பது ஒரு query-க்குள் இருக்கும் இன்னொரு query. உள்ளே இருப்பது முதலில் ஓடும், அதன் விடையை வெளியே இருப்பது பயன்படுத்தும்.",
            "task": "`cancelled` ஆன order உள்ள customers-ன் `name` காட்டு. ஒரு subquery பயன்படுத்து.",
            "hint": "உள்ளே: cancelled orders-ன் `customer_id`. வெளியே: `id IN (...)`."},
     "idea": "A subquery is a query inside a query. The inner one runs first, and the outer one uses its answer.",
     "query": "SELECT id, total FROM orders WHERE total > (SELECT AVG(total) FROM orders)",
     "task": "Show the `name` of each customer who has a `cancelled` order. Use a subquery.",
     "hint": "Inside: the `customer_id` of the cancelled orders. Outside: `id IN (...)`.",
     "answer": "SELECT name FROM customers WHERE id IN (SELECT customer_id FROM orders WHERE status = 'cancelled')"},
    {"title": "EXISTS",
     "ta": {"idea": "இந்த subquery வெளி row-ன் மதிப்பை பயன்படுத்துகிறது. அதனால் ஒவ்வொரு row-க்கும் மீண்டும் ஓடி, 'பொருந்தும் row இருக்கிறதா?' என்று கேட்கும்.",
            "task": "`pending` order இல்லாத customers-ன் `name` காட்டு.",
            "hint": "`NOT EXISTS` பயன்படுத்து. Subquery-ல் `o.status = 'pending'` சேர்."},
     "idea": "This subquery uses a value from the outer row. So it runs again for each row and asks: is there a match?",
     "query": "SELECT c.name FROM customers c WHERE EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.id AND o.total > 5000)",
     "task": "Show the `name` of each customer who has no `pending` order.",
     "hint": "Use `NOT EXISTS`, and test `o.status = 'pending'` in the subquery.",
     "answer": "SELECT c.name FROM customers c WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.id AND o.status = 'pending')"},
]


def check(text: str, lesson: dict, small: bytes, large: bytes) -> tuple[bool, str]:
    """Compare results, not text, so any correct query passes. Return (correct, message)."""
    try:
        tree, answer = analyzer.parse(text), analyzer.parse(lesson["answer"])
        if reason := sandbox.can_run(tree):
            return False, reason
        names, got = sandbox.result(small, tree)
        wanted_names, wanted = sandbox.result(small, answer)
        if len(names) != len(wanted_names):
            return False, f"Your result has {len(names)} column(s). The task needs {len(wanted_names)}."
        if got != wanted and sorted(map(repr, got)) == sorted(map(repr, wanted)):
            if answer.args.get("order"):
                return False, "The rows are right, but the order is not."
        elif got != wanted:
            if len(got) != len(wanted):
                return False, f"Your result has {len(got)} row(s). The right answer has {len(wanted)}."
            return False, "The number of rows is right, but some values are not. Check the columns and their order."
        # A larger database catches answers that fit the small one only by luck
        if not answer.args.get("limit"):
            _, got = sandbox.result(large, tree, indexes=sandbox.LINKS)
            _, wanted = sandbox.result(large, answer, indexes=sandbox.LINKS)
            if sorted(map(repr, got)) != sorted(map(repr, wanted)):
                return False, "This works on the small tables, but not on a larger database. Check your conditions."
    except (analyzer.QueryError, sandbox.SandboxError) as e:
        return False, str(e)
    return True, "Correct."
