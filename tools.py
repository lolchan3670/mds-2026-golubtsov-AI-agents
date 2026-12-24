import re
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


def search_docs(query):
    words = {word[:6] for word in re.findall(r"\w{3,}", query.lower())}
    hits = []
    for name in ("rules.md", "courses.md"):
        text = (SHOP / name).read_text(encoding="utf-8")
        for section in text.split("\n## ")[1:]:
            title = section.splitlines()[0]
            score = sum(word in section.lower() for word in words)
            score += sum(word in title.lower() for word in words)
            if score:
                hits.append((score, name + ": " + section.strip()))
    return [text for score, text in sorted(hits, reverse=True)[:3]]


def find_courses(query):
    with open(SHOP / "courses.md", encoding="utf-8") as file:
        courses = file.read().split("\n## ")[2:]

    results = []
    for course in courses:
        name = course.split("\n")[0]
        if query.strip().lower() in name.lower():
            results.append(course.strip())
    return results


TODAY = "2026-12-15"


def refund_order(email, order_id, reason="", confirm=False):
    orders = find_orders(email, order_id) if order_id else []
    if not orders:
        return "Заказ не найден"
    order = orders[0]
    if order["status"] == "refunded":
        return "Возврат уже оформлен"
    if order["status"] != "paid":
        return "Заказ не оплачен"
    if order["start_date"] <= TODAY:
        if order["created_at"] < "2026-12-01" or order["progress_pct"] >= 30:
            return "Заказ не подходит под условия возврата"

    amount = order["amount"]
    if confirm is not True:
        return f"Можно вернуть {amount} ₽"

    with closing(connect()) as db, db:
        result = db.execute("UPDATE orders SET status = 'refunded' WHERE id = ? AND status = 'paid'", (order_id,))
        if not result.rowcount:
            return "Заказ уже не оплачен"
        db.execute("INSERT INTO refunds (order_id, amount, created_at, reason) VALUES (?, ?, ?, ?)",
                   (order_id, amount, TODAY, reason))
    return f"Возврат оформлен. {amount} ₽ поступят на карту за 5–10 рабочих дней"


def issue_certificate(email, order_id, confirm=False):
    orders = find_orders(email, order_id) if order_id else []
    if not orders:
        return "Заказ не найден"
    order = orders[0]
    with closing(connect()) as db, db:
        row = db.execute("SELECT created_at FROM certificates WHERE order_id = ?", (order_id,)).fetchone()
        if row:
            return f"Сертификат уже выдан {row['created_at']}"
        if order["status"] != "paid":
            return "Для сертификата нужен оплаченный заказ"
        if order["progress_pct"] < 80:
            return "Для сертификата нужно пройти не менее 80% курса"
        if confirm is not True:
            return "Можно выдать сертификат"
        db.execute("INSERT INTO certificates (order_id, created_at) VALUES (?, ?)", (order_id, TODAY))
    return f"Сертификат выдан {TODAY}"
