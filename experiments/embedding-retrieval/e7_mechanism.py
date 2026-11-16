"""E7. Hypothesis: rewriting each note as a domain-free mechanism with the configured OpenAI
model, embedding the rewrites with bge-small (no prefix), and ranking the same candidate pairs
as E6 (different domain tags, not linked within 2 hops) by cosine of the rewrites puts at least
ceil(5/7 x planted) planted analogies in the top `planted` pairs.
Falsifier: fewer than that. Primary corpus: the replay agent's e6b_independent_corpus.py
(gate 6 of 8). Secondary: e6_bridges.py's corpus.
The model is not deterministic, so every rewrite is saved to ABSTRACTIONS (the raw observation);
a replay with the same file skips the API and must reproduce the ranking exactly.
Usage: python e7_mechanism.py CORPUS.py ABSTRACTIONS.json [PORT]"""
import ast
import hashlib
import itertools
import json
import math
import sys
import urllib.request
from pathlib import Path

import numpy as np

CORPUS, CACHE = Path(sys.argv[1]), Path(sys.argv[2])
PORT = sys.argv[3] if len(sys.argv) > 3 else "18931"
PROMPT = (
    "Rewrite the note below as the abstract mechanism it describes, in one or two "
    "sentences. Use no domain-specific nouns: no field names, technologies, organisms, "
    "materials, or proper names. Describe only the causal structure, such as what "
    "accumulates, what limits what, or what feeds back on what.\n\nNote: "
)


def corpus_constants(path: Path) -> dict:
    tree = ast.parse(path.read_text())
    wanted = {"ANALOGY_PAIRS", "LINKED_ANALOGY", "TRIPLES"}
    return {
        node.targets[0].id: ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id in wanted
    }


def abstract(texts: list[str]) -> list[str]:
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    missing = [t for t in texts if hashlib.sha256(t.encode()).hexdigest() not in cache]
    if missing:
        sys.path.insert(0, ".")
        from openai import OpenAI

        from app.core.settings import settings

        llm = settings.llm
        client = OpenAI(api_key=llm.api_key, base_url=getattr(llm, "base_url", None))
        for text in missing:
            response = client.responses.create(model=llm.model, input=PROMPT + text)
            cache[hashlib.sha256(text.encode()).hexdigest()] = {
                "note": text,
                "mechanism": response.output_text.strip(),
                "model": llm.model,
            }
        CACHE.write_text(json.dumps(cache, indent=1))
    return [cache[hashlib.sha256(t.encode()).hexdigest()]["mechanism"] for t in texts]


def embed(texts: list[str]) -> np.ndarray:
    body = json.dumps({"input": texts}).encode()
    request = urllib.request.Request(
        f"http://127.0.0.1:{PORT}/v1/embeddings", body, {"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        data = sorted(json.load(response)["data"], key=lambda d: d["index"])
    vectors = np.array([item["embedding"] for item in data])
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


constants = corpus_constants(CORPUS)
notes, links, planted = {}, set(), set()
for a, b in constants["ANALOGY_PAIRS"]:
    notes[a[0]], notes[b[0]] = a[1:], b[1:]
    pair = frozenset((a[0], b[0]))
    (links if (a[0], b[0]) == tuple(constants["LINKED_ANALOGY"]) else planted).add(pair)
for anchor, related, unrelated in constants["TRIPLES"]:
    for note in (anchor, related, unrelated):
        notes[note[0]] = note[1:]
    links.add(frozenset((anchor[0], related[0])))
neighbors = {n: {m for link in links if n in link for m in link if m != n} for n in notes}


def near(x: str, y: str) -> bool:
    return y in neighbors[x] or any(y in neighbors[m] for m in neighbors[x])


ids = sorted(notes)
mechanisms = dict(zip(ids, abstract([notes[i][1] for i in ids]), strict=True))
vectors = dict(zip(ids, embed([mechanisms[i] for i in ids]), strict=True))
candidates = sorted(
    (
        (float(vectors[x] @ vectors[y]), x, y)
        for x, y in itertools.combinations(ids, 2)
        if notes[x][0] != notes[y][0] and not near(x, y)
    ),
    reverse=True,
)
gate = math.ceil(5 * len(planted) / 7)
hits = sum(frozenset((x, y)) in planted for _, x, y in candidates[: len(planted)])
print(f"corpus={CORPUS.name} notes={len(ids)} candidate_pairs={len(candidates)} planted={len(planted)}")
for score, x, y in candidates[:12]:
    tag = "PLANTED" if frozenset((x, y)) in planted else "-"
    print(f"{score:.3f} {tag:7} {x}({notes[x][0]}) ~ {y}({notes[y][0]})")
ranks = sorted(
    i + 1 for i, (_, x, y) in enumerate(candidates) if frozenset((x, y)) in planted
)
print(f"planted ranks: {ranks}")
print(f"precision@{len(planted)} = {hits}/{len(planted)} gate={gate}")
sys.exit(0 if hits >= gate else 1)
