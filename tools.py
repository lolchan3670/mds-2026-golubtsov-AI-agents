import sqlite3
from contextlib import closing
from pathlib import Path


SHOP = Path(__file__).parent / "shop"
DB = SHOP / "shop.db"


def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    if not db.execute("SELECT name FROM sqlite_master WHERE name = 'orders'").fetchone():
        db.executescript((SHOP / "shop.sql").read_text(encoding="utf-8"))
    return db


def find_orders(email, order_id=None):
    if not email or not email.strip():
        return []

    sql = """
        SELECT o.id, c.title, o.status, o.amount, o.created_at, o.progress_pct, c.start_date
        FROM orders o
        JOIN customers u ON u.id = o.customer_id
        JOIN courses c ON c.id = o.course_id
        WHERE u.email = ? AND (? IS NULL OR o.id = ?)
    """
    with closing(connect()) as db:
        return [dict(row) for row in db.execute(sql, (email.strip().lower(), order_id, order_id))]

def find_courses(query):
    with open(SHOP / "courses.md", encoding="utf-8") as file:
        courses = file.read().split("\n## ")[2:]

    results = []
    for course in courses:
        name = course.split("\n")[0]
        if query.strip().lower() in name.lower():
            results.append(course.strip())
    return results
