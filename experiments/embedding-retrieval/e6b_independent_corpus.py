"""E6b replay with an independent corpus (disturbance: different author and tagger).
Hypothesis and ranking unchanged from e6b_surprise.py. Corpus written by the replaying agent:
9 analogy pairs (one linked, so 8 planted) and 9 triples, with adjacent-field distractors
(compilers/operating-systems/concurrency, coding-theory/computer-networks,
immunology/epidemiology, statistics/machine-learning, ecology/soil-science/evolutionary-biology,
economics/monetary-policy). Gate: ceil(5/7 * planted) = 6 of 8 in the top 8.
Usage: python e6b_independent_corpus.py [PORT]   (default 18931)"""
import itertools
import math
import json
import sys
import urllib.request

import numpy as np

PORT = sys.argv[1] if len(sys.argv) > 1 else "18931"
URL = f"http://127.0.0.1:{PORT}/v1/embeddings"

# (id, domain, text)
ANALOGY_PAIRS = [
    (("va", "immunology", "Vaccination exposes the immune system to a weakened pathogen so it learns to resist the real infection."),
     ("ch", "site-reliability", "Chaos engineering injects small controlled failures into production so the system learns to survive real outages.")),
    (("gp", "distributed-computing", "Gossip protocols spread an update as each node tells a few random peers, reaching every node in logarithmic rounds."),
     ("ep", "epidemiology", "An infectious disease spreads as each infected person passes it to a few contacts until most of the population is reached.")),
    (("mc", "economics", "Market competition weeds out inefficient firms; survivors are those whose products fit customer demand."),
     ("ns", "evolutionary-biology", "Natural selection removes less fit organisms; survivors are those whose traits suit the environment.")),
    (("pc", "statistical-physics", "Percolation threshold: once enough sites are open, a connected path suddenly spans the whole lattice."),
     ("tp", "sociology", "Social tipping point: once enough people adopt a norm, it suddenly spreads through the whole population.")),
    (("mx", "concurrency", "A mutex lets only one thread enter the critical section at a time; the others wait their turn."),
     ("ob", "traffic-engineering", "A one-lane bridge lets only one direction of cars cross at a time; the others wait at a signal.")),
    (("ec", "coding-theory", "Error-correcting codes add parity bits so the receiver can detect and repair corrupted bits."),
     ("dp", "molecular-biology", "DNA polymerase proofreads each new strand, detecting and repairing mismatched bases.")),
    (("fb", "forestry", "Firebreaks are cleared strips of land that stop a wildfire from spreading to the rest of the forest."),
     ("cb", "microservices", "A circuit breaker stops calling a failing service so one failure does not cascade through the whole system.")),
    (("gc", "memory-management", "Garbage collection reclaims memory that no live object references and returns it for reuse."),
     ("dc", "soil-science", "Fungi and bacteria decompose dead organisms and return their nutrients to the soil for reuse.")),
    (("lb", "web-infrastructure", "A load balancer sends each incoming request to the least busy server."),
     ("sq", "retail", "Shoppers at a supermarket join the shortest checkout queue.")),
]
LINKED_ANALOGY = ("lb", "sq")  # already connected, so it is not a new bridge
# (anchor, related, unrelated) as (id, domain, text)
TRIPLES = [
    (("k1", "compilers", "A compiler's register allocator assigns variables to a limited set of CPU registers."),
     ("k2", "compilers", "Compiler optimizations inline small functions to remove call overhead."),
     ("k3", "cooking", "Braising cooks tough meat slowly in liquid until it turns tender.")),
    (("o1", "operating-systems", "The OS scheduler assigns threads to CPU cores using time slices."),
     ("o2", "operating-systems", "Virtual memory maps each process's addresses to physical pages."),
     ("o3", "astronomy", "A neutron star is the collapsed core of a massive star.")),
    (("y1", "cryptography", "Public-key encryption lets anyone encrypt a message that only the private key holder can decrypt."),
     ("y2", "cryptography", "Hash functions map inputs to fixed-size digests that are hard to invert."),
     ("y3", "linguistics", "Tonal languages use pitch to distinguish word meanings.")),
    (("n1", "computer-networks", "TCP retransmits lost packets after a timeout to guarantee delivery."),
     ("n2", "computer-networks", "Routers forward packets along the shortest path in a routing table."),
     ("n3", "architecture", "Gothic cathedrals use flying buttresses to support tall walls.")),
    (("a1", "immunology", "Antibodies bind antigens on a pathogen and mark it for destruction."),
     ("a2", "immunology", "T cells kill infected cells that display foreign peptides."),
     ("a3", "sailing", "Sailboats tack in a zigzag to make progress upwind.")),
    (("p1", "statistics", "A p-value is the probability of data this extreme if the null hypothesis is true."),
     ("p2", "statistics", "Confidence intervals give a range likely to contain the true parameter."),
     ("p3", "dance", "Ballet dancers spot a fixed point to avoid dizziness during turns.")),
    (("m1", "machine-learning", "Overfitting happens when a model memorizes training noise and fails on new data."),
     ("m2", "machine-learning", "Dropout randomly disables neurons during training to reduce overfitting."),
     ("m3", "pottery", "Kiln firing hardens clay into ceramic.")),
    (("e1", "ecology", "Keystone species like sea otters hold a food web together; removing them collapses it."),
     ("e2", "ecology", "Predator and prey populations oscillate as each limits the other."),
     ("e3", "typography", "Serif fonts add small strokes at the ends of letters.")),
    (("f1", "monetary-policy", "Inflation erodes purchasing power as prices rise across the economy."),
     ("f2", "monetary-policy", "Central banks raise interest rates to cool inflation."),
     ("f3", "knitting", "Cable knitting crosses stitches to form twisted patterns.")),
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
gate = math.ceil(5 * len(planted) / 7)
print(f"gate = {gate}")
sys.exit(0 if hits >= gate else 1)
