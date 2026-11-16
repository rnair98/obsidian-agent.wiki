"""E6b (E6 re-ranked; E6 was falsified at 2/7, its false positives joined adjacent fields).
Hypothesis: ranking the same candidate pairs by surprise = cos(note_x, note_y) minus
cos(domain_tag_x, domain_tag_y), with tags embedded as plain words, puts at least
5 of the 7 planted, unlinked cross-domain analogies in its top 7.
Falsifier: fewer than 5 planted analogies in the top 7.
Corpus: E4's 8 analogy pairs (one pair is linked, so it must be excluded) plus E5's anchors,
related notes (same domain, linked from the anchor), and unrelated notes, each with a domain.
Precision is a lower bound: unplanned genuine bridges count as misses; the top list is printed.
Bias: the experimenter wrote and tagged every note. No randomness.
Usage: python e6_bridges.py [PORT]   (default 18931)"""
import itertools
import json
import sys
import urllib.request

import numpy as np

PORT = sys.argv[1] if len(sys.argv) > 1 else "18931"
URL = f"http://127.0.0.1:{PORT}/v1/embeddings"

# (id, domain, text)
ANALOGY_PAIRS = [
    (("pa", "network-science", "Preferential attachment drives citation inequality. Well-cited papers attract more citations."),
     ("me", "sociology", "Matthew effect in scientific reward. Eminent scientists receive disproportionate credit.")),
    (("sa", "optimization", "Simulated annealing escapes local minima. Random moves shrink as temperature falls."),
     ("ma", "materials", "Metallurgical annealing relieves crystal defects. Slow cooling settles atoms.")),
    (("bp", "distributed-systems", "Backpressure in streaming pipelines. Slow consumers signal producers to slow down."),
     ("hf", "physiology", "Negative feedback in hormone regulation. Rising output suppresses its own production.")),
    (("ee", "machine-learning", "Exploration-exploitation tradeoff in bandits. Try new arms or exploit the best known."),
     ("of", "ecology", "Optimal foraging theory. Animals leave a patch when its yield falls below average.")),
    (("rf", "reliability", "Redundancy improves fault tolerance. Spare components keep a system running."),
     ("gd", "genetics", "Gene duplication buffers mutations. Spare copies keep function when one breaks.")),
    (("gr", "machine-learning", "Gradient descent follows the steepest slope downhill on the loss surface."),
     ("wd", "hydrology", "Water drainage follows steepest descent. Runoff takes the steepest path downhill.")),
    (("td", "software", "Technical debt compounds like interest. Shortcuts make later changes costlier."),
     ("ci", "finance", "Compound interest grows exponentially. Interest is earned on interest.")),
    (("bt", "operations", "Bottleneck determines system throughput. The slowest stage limits output."),
     ("lm", "agronomy", "Liebig's law of the minimum. Growth is limited by the scarcest resource.")),
]
LINKED_ANALOGY = ("bt", "lm")  # already connected, so it is not a new bridge
# (anchor, related, unrelated) as (id, domain, text)
TRIPLES = [
    (("c1", "software", "Caching trades memory for latency. Stored results avoid recomputation."),
     ("c2", "software", "Cache invalidation is hard. Stale entries must be evicted."),
     ("c3", "baking", "Sourdough needs a mature starter. Wild yeast leavens dough over hours.")),
    (("i1", "distributed-systems", "Idempotent operations are safe to retry; twice equals once."),
     ("i2", "distributed-systems", "Exponential backoff spaces out retries to ease load."),
     ("i3", "oceanography", "Tides follow the moon. Gravity pulls ocean water into two bulges.")),
    (("s1", "learning", "Spaced repetition improves long-term recall by reviewing before forgetting."),
     ("s2", "learning", "Sleep consolidates memories by replaying the day's learning."),
     ("s3", "programming-languages", "Rust's borrow checker rejects data races at compile time.")),
    (("l1", "operations", "Little's law: items in a system equal arrival rate times time in system."),
     ("l2", "operations", "Utilization near 100% makes queueing delay explode."),
     ("l3", "botany", "Photosynthesis converts light into chemical energy in chloroplasts.")),
    (("w1", "databases", "Write-ahead logging makes databases durable: the log is written first."),
     ("w2", "databases", "B-tree indexes keep keys sorted so range scans read contiguous pages."),
     ("w3", "music", "The violin's sound comes from bowed strings vibrating a hollow body.")),
    (("b1", "psychology", "Confirmation bias favors evidence that supports existing beliefs."),
     ("b2", "psychology", "Anchoring makes the first number heard skew later estimates."),
     ("b3", "geology", "Granite forms from slowly cooled magma deep underground.")),
]

notes = {}
links = set()
planted = set()
for (a, b) in ANALOGY_PAIRS:
    notes[a[0]] = a[1:]
    notes[b[0]] = b[1:]
    pair = frozenset((a[0], b[0]))
    if (a[0], b[0]) == LINKED_ANALOGY:
        links.add(pair)
    else:
        planted.add(pair)
for anchor, related, unrelated in TRIPLES:
    for note in (anchor, related, unrelated):
        notes[note[0]] = note[1:]
    links.add(frozenset((anchor[0], related[0])))


def within_two_hops(x: str, y: str) -> bool:
    neighbors = {n: {m for link in links if n in link for m in link if m != n} for n in notes}
    return y in neighbors[x] or any(y in neighbors[m] for m in neighbors[x])


def embed(texts: list[str]) -> np.ndarray:
    body = json.dumps({"input": texts}).encode()
    request = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        data = sorted(json.load(response)["data"], key=lambda d: d["index"])
    vectors = np.array([item["embedding"] for item in data])
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


ids = sorted(notes)
vectors = dict(zip(ids, embed([notes[i][1] for i in ids]), strict=True))
domains = sorted({domain for domain, _ in notes.values()})
tag_vectors = dict(zip(domains, embed([d.replace("-", " ") for d in domains]), strict=True))
candidates = sorted(
    (
        (
            float(vectors[x] @ vectors[y] - tag_vectors[notes[x][0]] @ tag_vectors[notes[y][0]]),
            x,
            y,
        )
        for x, y in itertools.combinations(ids, 2)
        if notes[x][0] != notes[y][0] and not within_two_hops(x, y)
    ),
    reverse=True,
)
top = candidates[: len(planted)]
hits = sum(frozenset((x, y)) in planted for _, x, y in top)
print(f"notes={len(ids)} candidate_pairs={len(candidates)} planted={len(planted)}")
for score, x, y in candidates[:12]:
    tag = "PLANTED" if frozenset((x, y)) in planted else "-"
    print(f"{score:.3f} {tag:7} {x}({notes[x][0]}) ~ {y}({notes[y][0]})")
excluded = [s for s, x, y in candidates if frozenset((x, y)) == frozenset(LINKED_ANALOGY)]
print(f"linked analogy excluded: {not excluded}")
print(f"precision@{len(planted)} = {hits}/{len(planted)}")
sys.exit(0 if hits >= 5 else 1)
