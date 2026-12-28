"""Small BM25 retrieval over the hotel's own documents."""
import math
import re
from collections import Counter
from pathlib import Path

KNOWLEDGE = Path(__file__).with_name("knowledge")
STOP = set("a an and are at be can do for i in is it my of on or our the there to we what when you your".split())


def stem(word):
    """Just enough for "parking"/"park" and "dogs"/"dog"."""
    if len(word) > 5 and word.endswith("ing"):
        return word[:-3]
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


def tokens(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [stem(w) for w in words if w not in STOP]


def sections(folder=KNOWLEDGE):
    found = []
    for path in sorted(folder.glob("*.md")):
        for block in re.split(r"(?m)^# ", path.read_text(encoding="utf-8"))[1:]:
            title, _, body = block.partition("\n")
            found.append({"title": title.strip(), "text": body.strip(), "source": path.name})
    return found


def search(query, docs=None, limit=2, k1=1.5, b=0.75):
    docs = sections() if docs is None else docs
    # The title counts twice: it is the best summary of a section.
    bags = [Counter(tokens(f"{d['title']} {d['title']} {d['text']}")) for d in docs]
    average = sum(sum(bag.values()) for bag in bags) / len(bags)
    scored = []
    for doc, bag in zip(docs, bags):
        length, score = sum(bag.values()), 0.0
        for word in set(tokens(query)):
            if bag[word]:
                having = sum(1 for other in bags if other[word])
                idf = math.log(1 + (len(bags) - having + 0.5) / (having + 0.5))
                score += idf * bag[word] * (k1 + 1) / (bag[word] + k1 * (1 - b + b * length / average))
        if score:
            scored.append((score, doc))
    return [doc for _, doc in sorted(scored, key=lambda pair: -pair[0])[:limit]]
