from tempfile import TemporaryDirectory
import unittest
from cache import Local, resolve
from warehouse import publish, report


class PipelineTest(unittest.TestCase):
    def test_publication_boundary_and_weighting(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        store = Local(tmp.name)
        resolve(store,"a.txt",b"Sea. Sea.",["words"])
        self.assertEqual(report(store)["files"],0)
        self.assertEqual(publish(store,"Manual")["added"],1)
        resolve(store,"b.txt",b"Sea wind rain snow.",["lengths"])
        self.assertEqual(report(store)["files"],1)
        self.assertEqual(publish(store,"Scheduled")["added"],1)
        self.assertEqual(publish(store,"Manual")["added"],0)
        data = report(store)
        self.assertEqual(data["files"],2)
        self.assertEqual(data["words"],6)
        self.assertEqual(data["mean"],2)
        self.assertEqual(data["top_words"][0],("sea",3))
        self.assertEqual(len(data["runs"]),3)
