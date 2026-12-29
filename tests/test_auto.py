"""When a pool searches for new films by itself. Nothing here goes online."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pipeline"))
import common  # noqa: E402
import poolops  # noqa: E402
import pools  # noqa: E402
import serve  # noqa: E402


class Auto(unittest.TestCase):
    def started(self, times=1, after=25, **pool):
        p = dict({"name": "a", "new": 0, "to_grade": 40, "archived": False, "cut_at": 1}, **pool)
        other = dict(p, name="b", new=99)      # due, but the film isn't in it
        serve._auto_at.clear()
        with mock.patch.object(serve, "AUTO_AFTER", after), mock.patch.object(serve, "films", dict), \
                mock.patch.object(common, "read_db_grades", lambda *a: {}), mock.patch.object(pools, "assign", lambda *a: {}), \
                mock.patch.object(pools, "pools_of", lambda *a: ["a"]), \
                mock.patch.object(poolops, "overview", lambda *a: {"pools": [p, other]}), \
                mock.patch.object(serve, "start_pipeline") as go:
            for _ in range(times):
                serve.auto_search("someone", "film")
        return [c[0][1] for c in go.call_args_list]

    def test_enough_new_verdicts(self):
        self.assertEqual(self.started(new=24), [])
        self.assertEqual(self.started(new=25), ["a"])

    def test_sooner_when_the_reel_runs_out(self):
        self.assertEqual(self.started(new=3, to_grade=5), ["a"])
        self.assertEqual(self.started(new=2, to_grade=0), [])

    def test_not_over_and_over(self):
        self.assertEqual(self.started(times=5, new=30), ["a"])

    def test_left_alone(self):
        self.assertEqual(self.started(new=30, archived=True), [])
        self.assertEqual(self.started(new=30, cut_at=None), [])
        self.assertEqual(self.started(new=30, after=0), [])


if __name__ == "__main__":
    unittest.main()
