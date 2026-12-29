"""What you do has to still be there tomorrow. Everything runs in a temp folder."""
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pipeline"))
import common  # noqa: E402
import feelings  # noqa: E402
import intake  # noqa: E402
import poolops  # noqa: E402


class Server(unittest.TestCase):
    """A fresh copy with no data at all, the way someone first installs it."""

    def setUp(self):
        self.app = tempfile.mkdtemp(prefix="cinescope-store-")
        root = os.path.join(HERE, "..")
        shutil.copytree(os.path.join(root, "pipeline"), os.path.join(self.app, "pipeline"),
                        ignore=shutil.ignore_patterns("__pycache__"))
        for f in ("defaults.json", "starters.json", "serve.sh"):
            shutil.copy(os.path.join(root, f), self.app)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.log = open(os.path.join(self.app, "log"), "w+")
        self.srv = None
        self.start()

    def tearDown(self):
        self.stop(signal.SIGKILL)
        self.log.close()
        shutil.rmtree(self.app, ignore_errors=True)

    def start(self):
        # The dead proxy keeps the crawl a new pool sets off away from letterboxd.
        env = dict(os.environ, http_proxy="http://127.0.0.1:9", https_proxy="http://127.0.0.1:9", CINESCOPE_AUTO="0")
        env.pop("CINESCOPE_PROFILE", None)
        self.srv = subprocess.Popen([os.path.join(self.app, "serve.sh"), "--port", str(self.port)], env=env,
                                    stdout=self.log, stderr=subprocess.STDOUT, start_new_session=True)
        for _ in range(100):
            try:
                return self.get("/api/profiles")
            except (urllib.error.URLError, ConnectionError):
                time.sleep(0.1)
        self.fail("the server didn't start: " + self.output())

    def stop(self, how):
        if self.srv:
            try:
                os.killpg(self.srv.pid, how)
            except ProcessLookupError:
                pass
            self.srv.wait(10)
            self.srv = None

    def output(self):
        with open(self.log.name) as fh:
            return fh.read()

    def call(self, path, body=None):
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.port, path),
                                     None if body is None else json.dumps(body).encode())
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=20) as r:
            return r.read()

    def get(self, path):
        return json.loads(self.call(path))

    def post(self, path, body):
        return json.loads(self.call(path, body))

    def test_everything_survives_a_restart(self):
        self.assertIn(b"pname", self.call("/"))      # no one here yet: it asks who you are
        self.assertTrue(self.post("/api/profiles", {"name": "alex", "scale": "standard"})["ok"])
        self.assertTrue(self.post("/api/profiles", {"name": "sam", "scale": "top-heavy"})["ok"])
        p = "/api/p/alex"
        self.post(p + "/profile", {"title": "Alex B"})
        self.call(p + "/feel", {"picks": {}, "reacts": [], "text": ""})   # the web, with nothing on disk
        made = self.post(p + "/pools", {"title": "Rainy Sunday", "seeds": [{"slug": "a-film", "title": "A Film", "year": "1999"}],
                                        "notes": [{"slug": "a-film", "note": "loved how lonely it was"}]})
        self.assertTrue(made["ok"], made)
        name = made["url"].strip("/").split("/")[-1]
        self.post(p + "/pools/" + name, {"title": "Wet Sunday"})
        self.post(p + "/pools/%s/web" % name, {"state": {"text": "slow", "pulls": {"lonely": 1}}})
        self.post(p + "/grades/b-film", {"title": "B Film", "status": "seen", "rating": 5, "grade": 5, "pool": name})
        self.post(p + "/drafts/abcdef123456", {"title": "Half made", "named": True, "seeds": [{"slug": "a-film", "title": "A Film"}]})

        def everything():
            with open(os.path.join(self.app, "profiles", "alex", "profile.json")) as fh:
                prof = json.load(fh)
            with open(os.path.join(self.app, "profiles", "alex", "pools", name, "seeds.txt")) as fh:
                seeds = fh.read()
            with open(os.path.join(self.app, "profiles", "alex", "pools", name, "notes.json")) as fh:
                notes = json.load(fh)
            d = self.get(p + "/pools")
            return {"people": [(x["name"], x["title"]) for x in self.get("/api/profiles")], "profile": prof["title"],
                    "pools": [(x["name"], x["title"]) for x in d["pools"]], "drafts": [x["title"] for x in d["drafts"]],
                    "grades": [(g["slug"], g["rating"], g["pool"]) for g in self.get(p + "/grades")],
                    "seeded": "a-film" in seeds, "notes": [n["note"] for n in notes],
                    "web": b'"text": "slow"' in self.call("/p/alex/%s/web" % name)}
        want = {"people": [("alex", "Alex B"), ("sam", "sam")], "profile": "Alex B", "pools": [(name, "Wet Sunday")],
                "drafts": ["Half made"], "grades": [("b-film", 5, name)], "seeded": True,
                "notes": ["loved how lonely it was"], "web": True}
        self.assertEqual(everything(), want)
        for how in (signal.SIGTERM, signal.SIGKILL):      # asked to stop, then killed outright
            self.stop(how)
            self.start()
            self.assertEqual(everything(), want)
        self.assertNotIn("Traceback", self.output())

    def test_a_taken_port_says_so(self):
        r = subprocess.run([os.path.join(self.app, "serve.sh"), "--port", str(self.port)],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=20)
        self.assertEqual(r.returncode, 1)
        self.assertIn("is taken", r.stdout)
        self.assertNotIn("Traceback", r.stdout)


class Files(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="cinescope-files-")
        p = mock.patch.object(common, "PROFILES", self.dir)
        p.start()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.addCleanup(p.stop)
        intake.create_profile("alex")

    def test_edits_at_the_same_moment_all_land(self):
        seed = [{"slug": "a-film"}]
        for n in ("one", "two"):
            self.assertIsNone(intake.create_pool("alex", n, "", seed, {}))
        # A recut saves its weights from a process of its own.
        code = ("import sys; sys.path.insert(0, %r); import common; common.PROFILES = %r\n"
                "for i in range(40): common.set_pool_setting('w%%d' %% i, i, 'one', 'alex')"
                % (os.path.join(HERE, "..", "pipeline"), self.dir))
        other = subprocess.Popen([sys.executable, "-c", code])
        jobs = [threading.Thread(target=intake.create_pool, args=("alex", "p%d" % i, "", seed, {})) for i in range(12)]
        jobs += [threading.Thread(target=poolops.update, args=("alex", "two", {"description": "d%d" % i})) for i in range(12)]
        for j in jobs:
            j.start()
        for j in jobs:
            j.join()
        self.assertEqual(other.wait(), 0)
        got = common.load_profile("alex")["pools"]
        self.assertEqual(set(got), {"one", "two"} | {"p%d" % i for i in range(12)})
        self.assertEqual(len(got["one"]["settings"]), 40)
        self.assertTrue(got["two"]["description"])

    def test_a_failed_write_keeps_the_old_file(self):
        before = common.load_profile("alex")
        with mock.patch.object(os, "fsync", side_effect=OSError("disk full")):
            self.assertRaises(OSError, common.save_profile, {"name": "alex"}, "alex")
        self.assertEqual(common.load_profile("alex"), before)
        self.assertEqual([f for f in os.listdir(os.path.join(self.dir, "alex")) if f.endswith(".tmp")], [])

    def test_deleting_a_pool_keeps_its_verdicts(self):
        intake.create_pool("alex", "one", "", [{"slug": "a-film"}], {})
        common.save_grade("alex", {"slug": "b", "title": "B", "status": "seen", "rating": 4, "pool": "one", "ts": 1})
        poolops.delete("alex", "one")
        self.assertEqual(common.read_db_grades("alex")["b"]["rating"], 4)
        self.assertEqual(len(os.listdir(os.path.join(self.dir, "alex", "trash"))), 1)

    def test_a_new_machine_reads_films_as_they_arrive(self):
        film = lambda n: {"slug": "f%d" % n, "title": "Film %d" % n, "similar": [], "synopsis": "So lonely, pure solitude."}
        with mock.patch.object(feelings, "_state", {}), mock.patch.object(feelings, "STORE", os.path.join(self.dir, "feelings.json")), \
                mock.patch.object(feelings, "CACHE", self.dir):
            self.assertEqual(feelings.load({}), {})
            self.assertEqual(set(feelings.load({"f1": film(1)})), {"f1"})
            self.assertEqual(set(feelings.load({"f1": film(1), "f2": film(2)})), {"f1", "f2"})


if __name__ == "__main__":
    unittest.main()
