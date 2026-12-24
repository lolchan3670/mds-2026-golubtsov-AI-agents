import json
import tempfile
from pathlib import Path

import tools
from agent import execute, run_agent


original = tools.DB
with tempfile.TemporaryDirectory() as folder:
    tools.DB = Path(folder) / "shop.db"
    email = "anna.belova@example.com"
    assert not tools.find_orders(email, "A-102")
    assert not tools.find_orders("", "A-107")
    assert "один email" in execute("find_orders", {"email": email}, email + " x@example.com", None)

    args = {"email": email, "order_id": "A-107"}
    task = email + " A-107"
    assert "номер" in execute("refund_order", args, email, None)
    assert "неверные" in execute("refund_order", dict(args, confirm=True), task, None)
    assert "не подтверждена" in execute("refund_order", args, task, lambda q: False)
    assert tools.find_orders(email, "A-107")[0]["status"] == "paid"
    assert "7920" in execute("refund_order", args, task, lambda q: True)
    assert tools.find_orders(email, "A-107")[0]["status"] == "refunded"
    assert "уже" in tools.refund_order(email, "A-107", confirm=True)
    assert "80%" in tools.issue_certificate(email, "A-108")
    assert "выдан" in tools.issue_certificate(email, "A-105", confirm=True)
    assert "уже" in tools.issue_certificate(email, "A-105", confirm=True)

    with tools.closing(tools.connect()) as db:
        assert db.execute("SELECT amount FROM refunds WHERE order_id='A-107'").fetchone()[0] == 7920
        assert not db.execute("PRAGMA foreign_key_check").fetchall()

tools.DB = original
with open("dataset.jsonl", encoding="utf-8") as file:
    cases = [case for case in map(json.loads, file) if "source" in case]
for case in cases:
    assert case["source"] in tools.search_docs(case["task"])[0]
assert run_agent("Тест", max_steps=0)["steps"] == 0
print("Проверки пройдены")
