"""Validate the development plan and list tasks with satisfied dependencies."""

import json
import re
import sys
from datetime import datetime
from pathlib import Path

PLAN = Path(__file__).with_name("tasks.json")
CHECKS = {"automated", "static", "build", "acceptance", "docs"}
STATES = {"todo", "in_progress", "blocked", "done"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def has_text(value):
    return isinstance(value, str) and bool(value.strip())


def validate_checks(task):
    checks = task["checks"]
    key = task["id"]
    require(isinstance(checks, dict) and set(checks) == CHECKS, f"{key}: неверный набор проверок")
    for name, check in checks.items():
        label = f"{key}/{name}"
        if check is None:
            require(not task["done"], f"{label}: нет результата")
            continue
        require(isinstance(check, dict), f"{label}: нужен объект с результатом")
        require(check["result"] in ("pass", "fail", "blocked"), f"{label}: неверный результат")
        require(has_text(check["evidence"]), f"{label}: нет подтверждения")
        if task["done"]:
            require(check["result"] == "pass", f"{label}: проверка не пройдена")


def validate_task(task):
    key = task["id"]
    require(re.fullmatch(r"[A-Z]+-[0-9]{2,}", key), f"Неверный ID {key}")
    for field in ("title", "acceptance", "test"):
        require(has_text(task[field]), f"{key}: отсутствует {field}")
    deps = task["depends_on"]
    require(isinstance(deps, list) and all(map(has_text, deps)), f"{key}: неверные зависимости")
    require(len(deps) == len(set(deps)), f"{key}: повтор зависимости")
    state = task["status"]
    require(state in STATES, f"{key}: неизвестный статус")
    require(task["done"] is (state == "done"), f"{key}: status и done расходятся")
    for field in ("owner", "updated_at", "summary", "blocker", "next_step"):
        value = task[field]
        require(value is None or has_text(value), f"{key}: неверное поле {field}")
    if state != "todo":
        require(task["owner"] and task["updated_at"], f"{key}: нужны исполнитель и время")
    if task["updated_at"]:
        timestamp = datetime.fromisoformat(task["updated_at"].replace("Z", "+00:00"))
        require(timestamp.tzinfo, f"{key}: укажи часовой пояс")
    if state == "blocked":
        require(task["blocker"] and task["next_step"], f"{key}: опиши блокировку и следующий шаг")
    else:
        require(task["blocker"] is None, f"{key}: убери устаревшую блокировку")
    docs = task["docs"]
    require(isinstance(docs, list) and all(map(has_text, docs)), f"{key}: неверное поле docs")
    if task["done"]:
        require(docs and task["summary"] and task["next_step"], f"{key}: нет документации или итогов")
    validate_checks(task)


def validate(plan):
    require(plan["project"] == "ssh-rc" and plan["version"] == 1, "Неверная версия плана")
    require(plan["guide"] == "agents/README.md" and has_text(plan["rule"]), "Нет правил")
    tasks = {}
    require(isinstance(plan["phases"], list) and plan["phases"], "Нет этапов")
    for phase in plan["phases"]:
        require(has_text(phase["title"]), "У этапа нет названия")
        require(isinstance(phase["tasks"], list) and phase["tasks"], "Пустой этап")
        for task in phase["tasks"]:
            validate_task(task)
            key = task["id"]
            require(key not in tasks, f"{key}: повтор ID")
            tasks[key] = task

    visited = set()
    visiting = set()

    def visit(key):
        if key in visited:
            return
        require(key not in visiting, f"{key}: цикл зависимостей")
        visiting.add(key)
        for dep in tasks[key]["depends_on"]:
            require(dep in tasks, f"{key}: неизвестная зависимость {dep}")
            visit(dep)
            if tasks[key]["status"] in ("done", "in_progress"):
                require(tasks[dep]["done"], f"{key}: сначала заверши {dep}")
        visiting.remove(key)
        visited.add(key)

    for key in tasks:
        visit(key)
    return tasks


def main():
    try:
        tasks = validate(json.loads(PLAN.read_text(encoding="utf-8")))
    except (OSError, KeyError, TypeError, ValueError) as error:
        print(f"Ошибка плана: {error}", file=sys.stderr)
        return 1
    completed = sum(task["done"] for task in tasks.values())
    print(f"Выполнено {completed} из {len(tasks)}")
    for key, task in tasks.items():
        if task["status"] == "todo" and all(tasks[dep]["done"] for dep in task["depends_on"]):
            print(f"Доступно {key} — {task['title']}")
        elif task["status"] in ("in_progress", "blocked"):
            print(f"{task['status']} {key} — {task['blocker'] or task['owner']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
