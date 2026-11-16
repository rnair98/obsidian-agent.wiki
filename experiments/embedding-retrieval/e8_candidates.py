"""E8a: top-eight candidate recall ceiling before direct LLM judgment.

Hypothesis: union of top-eight cosine neighbors (including self, as vault similar
does), floor 0.5, different tags and more than two graph hops, contains at least
ceil(5/7 * planted) analogy pairs. Falsifier: fewer pairs in either corpus.
Usage: python -I e8_candidates.py CORPUS.py PORT
Seed: none; deterministic ranking, ties broken by note id.
"""
import ast
import hashlib
import json
import math
import sys
import urllib.request
from pathlib import Path

import numpy as np

path, port = Path(sys.argv[1]), int(sys.argv[2])
constants = {}
for node in ast.parse(path.read_text()).body:
    if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
        name = node.targets[0].id
        if name in {"ANALOGY_PAIRS", "LINKED_ANALOGY", "TRIPLES"}:
            constants[name] = ast.literal_eval(node.value)
notes, links, planted = {}, set(), set()
for a, b in constants["ANALOGY_PAIRS"]:
    notes[a[0]], notes[b[0]] = a[1:], b[1:]
    pair = frozenset((a[0], b[0]))
    target = links if tuple((a[0], b[0])) == tuple(constants["LINKED_ANALOGY"]) else planted
    target.add(pair)
for anchor, related, unrelated in constants["TRIPLES"]:
    for note in (anchor, related, unrelated):
        notes[note[0]] = note[1:]
    links.add(frozenset((anchor[0], related[0])))
neighbors = {n: {m for pair in links if n in pair for m in pair if m != n} for n in notes}
ids = sorted(notes)
request = urllib.request.Request(
    f"http://127.0.0.1:{port}/v1/embeddings",
    json.dumps({"input": [notes[n][1] for n in ids]}).encode(),
    {"Content-Type": "application/json"},
)
with urllib.request.urlopen(request, timeout=60) as response:
    data = sorted(json.load(response)["data"], key=lambda item: item["index"])
vectors = np.array([item["embedding"] for item in data])
assert len(vectors) == len(ids) and np.isfinite(vectors).all()
vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
scores = vectors @ vectors.T
candidates = set()
for i, x in enumerate(ids):
    for j in sorted(range(len(ids)), key=lambda j: (-scores[i, j], ids[j]))[:8]:
        y = ids[j]
        near = y in neighbors[x] or any(y in neighbors[m] for m in neighbors[x])
        if x != y and scores[i, j] >= 0.5 and notes[x][0] != notes[y][0] and not near:
            candidates.add(frozenset((x, y)))
hits = len(planted & candidates)
gate = math.ceil(5 * len(planted) / 7)
print(json.dumps({
    "corpus": path.name,
    "corpus_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    "notes": len(ids), "candidate_pairs": len(candidates),
    "planted": len(planted), "available": hits, "gate": gate,
    "missing": sorted(sorted(pair) for pair in planted - candidates),
    "linked_analogy_excluded": frozenset(constants["LINKED_ANALOGY"]) not in candidates,
}, sort_keys=True))
sys.exit(0 if hits >= gate else 1)
