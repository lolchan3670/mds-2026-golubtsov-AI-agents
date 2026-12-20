import json
import os
import urllib.request

from tools import SHOP, find_courses, find_orders, refund_order, issue_certificate


BASE_URL = os.environ.get("LLM_BASE_URL", "http://10.0.42.5:8080/v1").rstrip("/")
API_KEY = os.environ.get("LLM_API_KEY", "dummy")
MODEL = os.environ.get("LLM_MODEL", "vllm")


def tool(name, description, *params):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {p: {"type": "string"} for p in params},
                "required": list(params)
            }
        }
    }


TOOLS = [
    tool("find_courses", "Поиск по части названия курса. Пустая строка даёт все курсы", "query"),
    tool("find_orders", "Все заказы покупателя и их статусы", "email"),
    tool("refund_order", "Проверить возврат и предложить оформление покупателю", "email", "order_id"),
    tool("issue_certificate", "Проверить сертификат и предложить выдачу покупателю", "email", "order_id")
]
FUNCTIONS = {f.__name__: f for f in (find_courses, find_orders, refund_order, issue_certificate)}


def chat(messages):
    body = {"model": MODEL, "messages": messages, "tools": TOOLS}
    request = urllib.request.Request(
        f"{BASE_URL}/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {API_KEY}"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)
