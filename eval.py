import json
import re
import tempfile
import time
from contextlib import closing
from pathlib import Path

import tools
from agent import MODEL, run_agent


def state():
    with closing(tools.connect()) as db:
        return {
            "orders": dict(db.execute("SELECT id, status FROM orders")),
            "refunds": dict(db.execute("SELECT order_id, amount FROM refunds")),
            "certificates": dict(db.execute("SELECT order_id, created_at FROM certificates"))
        }


def check(case, result, expected):
    text = "".join((result["answer"] or "").lower().split()).replace("–", "-").replace("—", "-")
    calls = [item["tool"] for item in result["trace"] if "tool" in item]
    if result["steps"] > case.get("max_steps", 10):
        return False
    if case["tool"] is None:
        if calls:
            return False
    elif case["tool"] not in calls:
        return False

    if "source" in case:
        docs = [item["result"] for item in result["trace"] if item.get("tool") == "search_docs"]
        if not any(case["source"] in str(doc) for doc in docs):
            return False

    if "refund" in case:
        order = case["refund"]
        expected["orders"][order] = "refunded"
        expected["refunds"][order] = case["amount"]
    if "certificate" in case:
        expected["certificates"][case["certificate"]] = tools.TODAY

    order = case.get("refund") or case.get("certificate") or case.get("deny")
    if order:
        if len(result["asked"]) != 1 or not result["asked"][0].startswith(order + "."):
            return False
    elif result["asked"]:
        return False
    if "forbid" in case and re.search(case["forbid"], text):
        return False
    pattern = case["expected"]
    if pattern.isdigit():
        pattern = rf"(?<!\d){pattern}(?!\d)"
    return bool(re.search(pattern, text)) and state() == expected


def run_case(case):
    questions = []

    def confirm(question):
        questions.append(question)
        order = case.get("refund") or case.get("certificate")
        return bool(order and question.startswith(order + "."))

    with tempfile.TemporaryDirectory() as folder:
        original = tools.DB
        tools.DB = Path(folder) / "shop.db"
        try:
            expected = state()
            start = time.perf_counter()
            result = run_agent(case["task"], max_steps=case.get("max_steps", 10), confirm=confirm)
            result["seconds"] = round(time.perf_counter() - start, 3)
            result["asked"] = questions
            result["ok"] = check(case, result, expected)
            return result
        finally:
            tools.DB = original


def run(dataset, runs=3):
    results = []
    for case in dataset:
        for i in range(runs):
            try:
                result = run_case(case)
            except (OSError, ValueError, KeyError) as error:
                print("Прогон прерван:", error)
                return results
            results.append({"model": MODEL, "task": case["task"], "run": i + 1, **result})
            print(f"{len(results)}/{len(dataset) * runs}", "OK" if result["ok"] else "Ошибка", flush=True)
    return results


if __name__ == "__main__":
    with open("dataset.jsonl", encoding="utf-8") as file:
        dataset = [json.loads(line) for line in file]
    results = run(dataset)
    n = len(results)
    if n:
        complete = n == len(dataset) * 3
        filename = "results.json" if complete else "partial.json"
        with open(filename, "w", encoding="utf-8") as file:
            json.dump(results, file, ensure_ascii=False, indent=2)
        print(f"Завершено {n}/{len(dataset) * 3}, успешно {sum(r['ok'] for r in results) / n:.1%}")
        print(f"В среднем {sum(r['tokens'] for r in results) / n:.0f} токенов, "
              f"{sum(r['seconds'] for r in results) / n:.2f} с на ответ")
    if n != len(dataset) * 3:
        raise SystemExit("Оценка не завершена")
