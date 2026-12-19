import io
from itertools import combinations
import os
import tempfile
import unittest
from unittest.mock import patch
from app import app, OPTIONS, storage


class ApiTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, FOLIO_HOME=tmp.name, FOLIO_PASSWORD="", FOLIO_ACCOUNT="")
        env.start()
        self.addCleanup(env.stop)
        storage.cache_clear()
        self.addCleanup(storage.cache_clear)
        self.client = app.test_client()

    def send(self, choices, raw=b"Coffee. Tea? Coffee!", name="trial.txt"):
        return self.client.post("/api/analyse", headers={"X-Folio":"1"},
                                data={"analysis":list(choices), "file":(io.BytesIO(raw),name)})

    def test_combinations(self):
        for size in range(1,4):
            for subset in combinations(OPTIONS,size):
                response = self.send(subset)
                self.assertEqual(response.status_code,200)
                self.assertEqual(set(response.json).intersection(OPTIONS),set(subset))

    def test_rejections(self):
        self.assertEqual(self.send([]).status_code,400)
        self.assertEqual(self.send(["other"]).status_code,400)
        for raw in [b"", b"\0", b"\xff"]:
            self.assertEqual(self.send(OPTIONS, raw).status_code,400)
        self.assertEqual(self.send(OPTIONS, name="doc.pdf").status_code,400)
        self.assertEqual(self.send(OPTIONS,b"x"*(3*1024**2+1)).status_code,413)
        self.assertEqual(self.client.post("/api/publish").status_code,403)

    def test_publish_and_auth(self):
        self.send(["starts"])
        self.assertEqual(self.client.get("/api/report").json["files"],0)
        self.assertEqual(self.client.post("/api/publish",headers={"X-Folio":"1"}).json["added"],1)
        self.assertEqual(self.client.get("/api/report").json["files"],1)
        with patch.dict(os.environ,FOLIO_PASSWORD="test-only"):
            self.assertEqual(self.client.get("/health").status_code,200)
            self.assertEqual(self.client.get("/api/report").status_code,401)
            self.assertEqual(self.client.get("/api/report",auth=("reader","test-only")).status_code,200)
