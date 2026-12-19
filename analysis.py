"""COMM034 A1. The same counting rules serve the file and HTTP interfaces."""
import re
from collections import Counter
from pathlib import Path
from statistics import mean, median, pstdev
from unicodedata import normalize

STOP = frozenset("""
i me my myself we our ours ourselves you your yours yourself yourselves he him
his himself she her hers herself it its itself they them their theirs themselves
what which who whom this that these those am is are was were be been being have
has had having do does did doing a an the and but if or because as until while
of at by for with about against between into through during before after above
below to from up down in out on off over under again further then once here
there when where why how all any both each few more most other some such no
nor not only own same so than too very s t can will just don should now
""".split())
WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*")
END = re.compile(r"""[.!?]+(?:["'”’)\]]+)?(?=\s|$)""")
TITLE = re.compile(r"\b(mr|mrs|ms|dr|prof|st|rev)\.(?=\s+\w)")


def analyse(raw):
    text = normalize("NFC", raw.decode("utf-8-sig")).casefold().replace("’", "'")
    text = TITLE.sub(r"\1", text)
    words, starts, lengths = Counter(), Counter(), []
    for part in END.split(text):
        tokens = WORD.findall(part)
        if tokens:
            starts[tokens[0]] += 1
            lengths.append(len(tokens))
            words.update(w for w in tokens if w not in STOP)
    return {
        "words": words.most_common(50),
        "starts": starts.most_common(30),
        "lengths": {
            "mean": mean(lengths) if lengths else None,
            "median": median(lengths) if lengths else None,
            "sd": pstdev(lengths) if lengths else None,
        },
        "sentences": len(lengths),
        "tokens": sum(lengths),
    }


def word_frequency(filename):
    return analyse(Path(filename).read_bytes())["words"]


def sentence_starts(filename):
    return analyse(Path(filename).read_bytes())["starts"]


def sentence_lengths(filename):
    return analyse(Path(filename).read_bytes())["lengths"]
