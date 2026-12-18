"""Tamil text for the screens. SQL words and table names stay in English, as people use them at work."""
import re

TEXT = {
    # Learn page
    "See SQL move": "SQL நகர்வதை பார்",
    "Your turn": "இப்போது நீ முயற்சி செய்",
    "Your query": "உன் query",
    "Check my query": "என் query-ஐ சரிபார்",
    "Hint": "குறிப்பு",
    "Show the answer": "விடையை காட்டு",
    "Tables that you can use": "நீ பயன்படுத்தக்கூடிய tables",
    "The player shows your own query now.": "இப்போது உன் query தான் மேலே ஓடுகிறது.",
    "Show the example again": "மீண்டும் example-ஐ காட்டு",
    "Press Play above to watch your query.": "மேலே உள்ள ஓட்டு button-ஐ அழுத்தி உன் query-ஐ பார்.",
    "You solved every challenge. Try your own query on the **Analyze a query** page.":
        "எல்லா சவால்களையும் முடித்துவிட்டாய்! **Analyze a query** page-ல் உன் சொந்த query-ஐ முயற்சி செய்.",
    # Checks
    "Correct.": "சரியான விடை!",
    "The rows are right, but the order is not.": "Rows சரி, ஆனால் வரிசை தவறு.",
    "The number of rows is right, but some values are not. Check the columns and their order.":
        "Rows எண்ணிக்கை சரி, ஆனால் சில மதிப்புகள் தவறு. Columns-ஐயும் அவற்றின் வரிசையையும் சரிபார்.",
    "This works on the small tables, but not on a larger database. Check your conditions.":
        "சிறிய tables-ல் இது சரி, ஆனால் பெரிய database-ல் தவறான விடை வருகிறது. உன் நிபந்தனைகளை சரிபார்.",
    "Type a query first.": "முதலில் ஒரு query எழுது.",
    "Enter one query at a time.": "ஒரு நேரத்தில் ஒரு query மட்டும் எழுது.",
    "This is not a SELECT, INSERT, UPDATE or DELETE query. Check the first word.":
        "இது SELECT, INSERT, UPDATE அல்லது DELETE query இல்லை. முதல் சொல்லை சரிபார்.",
    "Only SELECT queries run on the sample database.": "Sample database-ல் SELECT queries மட்டும் ஓடும்.",
    # Analyze page
    "Paste a MySQL query. See what it does, why it is slow, and how to make it faster.":
        "ஒரு MySQL query-ஐ paste செய். அது என்ன செய்கிறது, ஏன் slow, எப்படி வேகமாக்குவது என்று பார்.",
    "Example": "உதாரணம்",
    "Analyze query": "Query-ஐ ஆராய்",
    "This view runs your query on tiny tables with 5 to 10 rows.": "இது 5 முதல் 10 rows உள்ள சிறிய tables-ல் உன் query-ஐ ஓட்டுகிறது.",
    "Use the row counts view for this query.": "இந்த query-க்கு Row counts-ஐ பயன்படுத்து.",
    "This is the logical order. The database can choose a different order to work faster.":
        "இது தர்க்க வரிசை. வேகத்திற்காக database வேறு வரிசையை தேர்ந்தெடுக்கலாம்.",
    "No common problem found.": "பொதுவான பிரச்சனை எதுவும் இல்லை.",
    "Fix:": "தீர்வு:",
    "No index to suggest for this query.": "இந்த query-க்கு புதிய index தேவை இல்லை.",
    "Check your existing indexes first. Each extra index makes INSERT and UPDATE a little slower.":
        "முதலில் ஏற்கனவே உள்ள indexes-ஐ பார். ஒவ்வொரு புதிய index-ம் INSERT, UPDATE-ஐ கொஞ்சம் slow ஆக்கும்.",
    "finds the WHERE rows without reading the full table": "முழு table-ஐ படிக்காமல் WHERE rows-ஐ கண்டுபிடிக்கும்",
    "finds the WHERE rows without reading the full table and can avoid a separate sort":
        "முழு table-ஐ படிக்காமல் WHERE rows-ஐ கண்டுபிடிக்கும், தனியாக வரிசைப்படுத்துவதையும் தவிர்க்கலாம்",
    "finds the matching rows for the JOIN quickly": "JOIN-க்கு பொருந்தும் rows-ஐ வேகமாக கண்டுபிடிக்கும்",
    # Counts, comparison and history
    'Each stack is one part of the query. A taller stack means more rows are left, on a log scale. The counts come from the sample database.':
        'ஒவ்வொரு அடுக்கும் query-ன் ஒரு பகுதி. உயரமான அடுக்கு என்றால் அதிக rows மீதி உள்ளன (log scale). எண்ணிக்கை sample database-ல் இருந்து வருகிறது.',
    'Each stack is one part of the query. There are no row counts.':
        'ஒவ்வொரு அடுக்கும் query-ன் ஒரு பகுதி. Rows எண்ணிக்கை இல்லை.',
    '**Before**':
        '**முன்**',
    '**After**':
        '**பின்**',
    'The query text stays the same.':
        'Query எழுத்தில் மாற்றம் இல்லை.',
    'Only the suggested indexes are added.':
        'பரிந்துரைத்த indexes மட்டும் சேர்க்கப்பட்டுள்ளன.',
    'Time on the sample database':
        'Sample database-ல் ஆகும் நேரம்',
    'How the database reads it:':
        'Database இதை எப்படி படிக்கிறது:',
    'The new version is slower on this data. Do not add these indexes without a test.':
        'இந்த data-ல் புதிய version slow. சோதிக்காமல் இந்த indexes-ஐ சேர்க்காதே.',
    'There is no clear difference on this data.':
        'இந்த data-ல் பெரிய வித்தியாசம் இல்லை.',
    'The two versions returned a different number of rows. Do not use the new version.':
        'இரண்டு versions-ம் வேறு எண்ணிக்கையில் rows தந்தன. புதிய version-ஐ பயன்படுத்தாதே.',
    '**First rows of the result**':
        '**முடிவின் முதல் rows**',
    'The sample runs on SQLite with 60,000 orders, so times on your MySQL server will differ. Use EXPLAIN there to confirm.':
        'இது 60,000 orders உள்ள SQLite-ல் ஓடுகிறது. உன் MySQL server-ல் நேரம் மாறும். அங்கே EXPLAIN பயன்படுத்தி உறுதி செய்.',
    'History stays until you close or reload this page.':
        'இந்த page-ஐ மூடும் வரை அல்லது reload செய்யும் வரை history இருக்கும்.',
    'Open again':
        'மீண்டும் திற',
    # Problems
    "SELECT * reads every column": "SELECT * எல்லா columns-ஐயும் படிக்கிறது",
    "The database reads and sends columns that you may not use.": "உனக்கு தேவை இல்லாத columns-ஐயும் database படித்து அனுப்புகிறது.",
    "List only the columns that you need.": "தேவையான columns-ஐ மட்டும் எழுது.",
    "The query returns the whole table": "Query முழு table-ஐயும் தருகிறது",
    "There is no WHERE and no LIMIT, so it gets slower as the table grows.": "WHERE, LIMIT இரண்டும் இல்லை. Table வளர வளர இது slow ஆகும்.",
    "Add a WHERE condition or a LIMIT.": "ஒரு WHERE நிபந்தனை அல்லது LIMIT சேர்.",
    "Every row pairs with every other row. 1,000 x 1,000 rows become 1,000,000.":
        "ஒவ்வொரு row-ம் எல்லா rows-உடனும் சேரும். 1,000 x 1,000 rows, 1,000,000 ஆகும்.",
    "Add an ON condition.": "ஒரு ON நிபந்தனை சேர்.",
    "The function runs on every row, so a normal index on that column does not help.":
        "இந்த function ஒவ்வொரு row-க்கும் ஓடுகிறது. அதனால் அந்த column-ல் உள்ள சாதாரண index உதவாது.",
    "Compare the column itself with a value or a range.": "Function இல்லாமல் column-ஐ நேரடியாக ஒரு மதிப்பு அல்லது range-உடன் ஒப்பிடு.",
    "An index is sorted by first letter, so the database must check every row.":
        "Index முதல் எழுத்தின்படி வரிசையில் இருக்கும். அதனால் database எல்லா rows-ஐயும் பார்க்க வேண்டும்.",
    "Use a pattern such as 'abc%', or a FULLTEXT index.": "'abc%' போன்ற pattern அல்லது FULLTEXT index பயன்படுத்து.",
    "OR is used on different columns": "வேறு வேறு columns-ல் OR பயன்படுத்தப்பட்டுள்ளது",
    "One index cannot cover both sides, so the database may read the full table.":
        "ஒரே index இரண்டு பக்கத்தையும் கவனிக்க முடியாது. அதனால் database முழு table-ஐயும் படிக்கலாம்.",
    "Index each column, or use two queries with UNION.": "ஒவ்வொரு column-க்கும் index போடு, அல்லது UNION உடன் இரண்டு queries பயன்படுத்து.",
    "NOT IN is used with a subquery": "Subquery-உடன் NOT IN பயன்படுத்தப்பட்டுள்ளது",
    "If the subquery returns even one NULL, the result is empty.": "Subquery ஒரு NULL தந்தாலும் முடிவு காலியாக வரும்.",
    "Use NOT EXISTS.": "NOT EXISTS பயன்படுத்து.",
    "ORDER BY RAND() sorts every row": "ORDER BY RAND() எல்லா rows-ஐயும் வரிசைப்படுத்துகிறது",
    "The database makes a random number for each row and then sorts them all.":
        "Database ஒவ்வொரு row-க்கும் ஒரு random எண் உருவாக்கி, பிறகு எல்லாவற்றையும் வரிசைப்படுத்துகிறது.",
    "Pick random ids in your application code.": "Random ids-ஐ உன் application code-ல் தேர்ந்தெடு.",
    "Each later page is slower than the one before it.": "ஒவ்வொரு அடுத்த page-ம் முந்தையதை விட slow ஆகும்.",
    "Remember the last id and use WHERE id > last_id.": "கடைசி id-ஐ நினைவில் வைத்து WHERE id > last_id பயன்படுத்து.",
    "A subquery runs once for each row": "ஒவ்வொரு row-க்கும் ஒரு subquery ஓடுகிறது",
    "The subquery uses a value from the outer row, so it repeats.": "Subquery வெளி row-ன் மதிப்பை பயன்படுத்துவதால் மீண்டும் மீண்டும் ஓடுகிறது.",
    "Use a JOIN with GROUP BY.": "GROUP BY உடன் JOIN பயன்படுத்து.",
    "It changes every row in the table.": "இது table-ல் உள்ள எல்லா rows-ஐயும் மாற்றும்.",
    "Add a WHERE condition before you run it.": "ஓட்டுவதற்கு முன் ஒரு WHERE நிபந்தனை சேர்.",
}
PATTERNS = [(re.compile(a), b) for a, b in [
    (r"^About ([\d.]+) times faster, with the same number of rows \((.*)\)\.$", r"சுமார் \1 மடங்கு வேகம், அதே எண்ணிக்கை rows (\2)."),
    (r"^Stopped after ([\d.]+) seconds, because the query is too slow\.$", r"Query மிகவும் slow, அதனால் \1 வினாடிகளுக்கு பிறகு நிறுத்தப்பட்டது."),
    (r"^(\d+) of (\d+) challenges solved$", r"\2-ல் \1 சவால்கள் முடிந்தன"),
    (r"^Next: (.*)$", r"அடுத்து: \1"),
    (r"^Your result has (\d+) column\(s\)\. The task needs (\d+)\.$", r"உன் முடிவில் \1 column உள்ளது. \2 தேவை."),
    (r"^Your result has (\d+) row\(s\)\. The right answer has (\d+)\.$", r"உன் முடிவில் \1 row உள்ளது. சரியான விடையில் \2 rows உள்ளன."),
    (r"^Line (\d+), near \"(.*)\": this word is not expected here\. Check the spelling and the order of the words\.$",
     r'வரி \1, "\2" அருகில் தவறு. Spelling-ஐயும் சொற்களின் வரிசையையும் சரிபார்.'),
    (r"^Line (\d+): there is an extra comma before \"(.*)\"\.$", r'வரி \1: "\2"-க்கு முன் ஒரு comma அதிகமாக உள்ளது.'),
    (r"^The sample database does not have this table: (.*)\.$", r"Sample database-ல் இந்த table இல்லை: \1."),
    (r"^(.*) is joined with no condition$", r"\1 நிபந்தனை இல்லாமல் சேர்க்கப்பட்டுள்ளது"),
    (r"^(.*) blocks the index$", r"\1 index-ஐ தடுக்கிறது"),
    (r"^The pattern (.*) starts with a wildcard$", r"\1 என்ற pattern wildcard-ல் தொடங்குகிறது"),
    (r"^OFFSET (\d+) reads rows and throws them away$", r"OFFSET \1 rows-ஐ படித்து வீணாக்குகிறது"),
    (r"^(UPDATE|DELETE) has no WHERE$", r"\1-ல் WHERE இல்லை"),
]]


def tr(text: str, lang: str) -> str:
    """Return the Tamil text, or the English text when there is no translation."""
    if lang != "ta" or text in TEXT:
        return TEXT[text] if lang == "ta" else text
    for pattern, new in PATTERNS:
        if pattern.match(text):
            return pattern.sub(new, text)
    return text
