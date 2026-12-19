import unittest
from pathlib import Path
from analysis import analyse, STOP, word_frequency, sentence_starts, sentence_lengths


class TestAnalysis(unittest.TestCase):
    def test_file_functions(self):
        path = Path(__file__).with_name("fixture.txt")
        self.assertEqual(word_frequency(path), [("bright", 2), ("blue", 1)])
        self.assertEqual(sentence_starts(path), [("the", 1), ("bright", 1)])
        self.assertEqual(sentence_lengths(path), {"mean": 2, "median": 2, "sd": 1})

    def test_quotes_and_titles(self):
        a = analyse("“Mr. Bennet can’t wait!” Can'T he? No...".encode())
        self.assertEqual(a["starts"], [("mr", 1), ("can't", 1), ("no", 1)])
        self.assertEqual(a["words"][0], ("can't", 2))
        self.assertEqual(a["tokens"], 7)

    def test_no_words(self):
        a = analyse(b"123 ... !!!")
        self.assertEqual(a["sentences"], 0)
        self.assertEqual(a["lengths"], dict.fromkeys(["mean", "median", "sd"]))

    def test_stop_list_and_normalisation(self):
        self.assertEqual(analyse(" ".join(STOP).encode())["words"], [])
        a = analyse("\ufeffCAFÉ cafe\u0301 well-read".encode())
        self.assertEqual(a["words"], [("café", 2), ("well", 1), ("read", 1)])
        self.assertEqual(a["lengths"]["sd"], 0)

    def test_limits(self):
        a = analyse(" ".join(f"word{chr(97+i//26)}{chr(97+i%26)}." for i in range(75)).encode())
        self.assertEqual((len(a["words"]), len(a["starts"])), (50, 30))
