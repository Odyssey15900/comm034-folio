from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
import unittest
import cache


class CacheTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = cache.Local(tmp.name)

    def test_rename_and_subsets(self):
        a = cache.resolve(self.store, 'one.txt', b"Tea!", ['words'])
        b = cache.resolve(self.store, 'other.txt', b"Tea!", ['lengths'])
        c = cache.resolve(self.store, 'one.txt', b"Tea?", ['starts'])
        self.assertEqual([a['cached'], b['cached'], c['cached']], [False, True, False])
        self.assertEqual(b['original'], 'one.txt')
        self.assertNotIn('words', b)
        self.assertEqual(len(self.store.records()), 2)

    def test_race(self):
        with ThreadPoolExecutor(6) as pool:
            rows = list(pool.map(lambda i: cache.resolve(self.store, str(i), b"Novel. "*2000, ['words']), range(10)))
        self.assertEqual(sum(not r["cached"] for r in rows), 1)
        self.assertEqual(len(self.store.records()), 1)

    def test_invalid_does_not_poison(self):
        for _ in range(2):
            with self.assertRaises(UnicodeDecodeError):
                cache.resolve(self.store, 'bad.txt', bytes([255]), ['words'])
        self.assertFalse(self.store.records())
