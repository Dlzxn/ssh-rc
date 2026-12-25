"""Regression tests for the task tracker. Run with unittest discovery."""

import json
import unittest

from check import PLAN, validate


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.first = dict(
            id="TEST-01", title="First", test="Run", acceptance="OK",
            status="todo", done=False, owner=None, blocker=None, updated_at=None,
            summary=None, next_step=None, docs=[], depends_on=[],
            checks=dict.fromkeys(("automated", "static", "build", "acceptance", "docs")),
        )
        self.second = dict(self.first, id="TEST-02", depends_on=["TEST-01"],
                           checks=self.first["checks"].copy())
        self.plan = dict(
            project="ssh-rc", version=1, guide="agents/README.md", rule="Test",
            phases=[dict(title="Test", tasks=[self.first, self.second])],
        )

    def finish(self, task):
        task.update(status="done", done=True, owner="test", updated_at="2026-01-01T10:00:00Z",
                    summary="Test result", docs=["README.md"], next_step="Continue")
        for name in task["checks"]:
            task["checks"][name] = dict(result="pass", evidence="Fixture only")

    def test_real_plan(self):
        validate(json.loads(PLAN.read_text(encoding="utf-8")))

    def test_valid_completion(self):
        self.finish(self.first)
        self.finish(self.second)
        validate(self.plan)

    def test_unknown_dependency(self):
        self.first["depends_on"] = ["UNKNOWN-01"]
        self.assertRaisesRegex(ValueError, "неизвестная зависимость", validate, self.plan)

    def test_cycle(self):
        self.first["depends_on"] = [self.second["id"]]
        self.assertRaisesRegex(ValueError, "цикл", validate, self.plan)

    def test_duplicate(self):
        self.second["id"] = self.first["id"]
        self.assertRaisesRegex(ValueError, "повтор ID", validate, self.plan)

    def test_unfinished_dependency(self):
        self.finish(self.second)
        self.assertRaisesRegex(ValueError, "сначала заверши", validate, self.plan)

    def test_missing_or_failed_checks(self):
        self.finish(self.first)
        for name, original in self.first["checks"].copy().items():
            for bad in (None, dict(result="fail", evidence="x"), dict(result="pass", evidence=" ")):
                with self.subTest(check=name, value=bad):
                    self.first["checks"][name] = bad
                    self.assertRaises(ValueError, validate, self.plan)
            self.first["checks"][name] = original

    def test_inconsistent_flag(self):
        self.first["done"] = True
        self.assertRaisesRegex(ValueError, "расходятся", validate, self.plan)

    def test_blocker_requires_follow_up(self):
        self.first.update(status="blocked", owner="test", updated_at="2026-01-01T10:00:00Z",
                          blocker="Missing test host")
        self.assertRaisesRegex(ValueError, "блокировку", validate, self.plan)
        self.first["next_step"] = "Connect test host"
        validate(self.plan)

    def test_missing_docs(self):
        self.finish(self.first)
        self.first["docs"] = []
        self.assertRaisesRegex(ValueError, "нет документации", validate, self.plan)


if __name__ == "__main__":
    unittest.main()
