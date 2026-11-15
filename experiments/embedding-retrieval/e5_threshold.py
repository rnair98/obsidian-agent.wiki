"""E5. Hypothesis: with bge-small-en-v1.5 (GGUF f16, CLS pooling, llama-server), note-to-note
cosine separates DUPLICATE pairs (same claim reworded) from every other class: there is a
threshold t with min(duplicate) > t > max(related, analogy, unrelated).
Falsifier: max(non-duplicate) >= min(duplicate), i.e. the classes overlap.
Secondary (reported, not gated): analogy and related scores sit above unrelated.
Both sides embed "title. body" with no query prefix (symmetric note-vs-note). No randomness.
Bias: the experimenter wrote every note; an independent replay must use its own fixture.
Usage: python e5_threshold.py [PORT]   (default 18931)"""
import json
import sys
import urllib.request

import numpy as np

PORT = sys.argv[1] if len(sys.argv) > 1 else "18931"
URL = f"http://127.0.0.1:{PORT}/v1/embeddings"

# anchor, duplicate (same claim reworded), related (same topic, different claim), unrelated
QUADS = [
    ("Caching trades memory for latency. Keeping computed results avoids recomputing them.",
     "Memoization spends storage to save time. Stored answers skip repeated work.",
     "Cache invalidation is hard. Stale entries must be evicted when the source changes.",
     "Sourdough needs a mature starter. Wild yeast leavens the dough over hours."),
    ("Idempotent operations are safe to retry. Running them twice has the same effect as once.",
     "A retry-safe call produces one outcome no matter how often it repeats.",
     "Exponential backoff spaces out retries. Waiting longer each time eases load.",
     "Tides follow the moon. Gravity pulls ocean water into two bulges."),
    ("Spaced repetition improves long-term recall. Reviewing just before forgetting strengthens memory.",
     "Reviewing material at growing intervals makes it stick for years.",
     "Sleep consolidates memories. The brain replays the day's learning at night.",
     "Rust's borrow checker rejects data races at compile time."),
    ("Little's law: average items in a system equal arrival rate times time in system.",
     "Queue length on average is throughput multiplied by mean wait time.",
     "Utilization near 100% makes queueing delay explode nonlinearly.",
     "Photosynthesis converts light into chemical energy in chloroplasts."),
    ("Conway's law: systems mirror the communication structure of the teams that build them.",
     "Software architecture ends up shaped like the org chart that produced it.",
     "Small teams ship faster because coordination cost grows with headcount.",
     "Volcanic soil is fertile because it is rich in minerals."),
    ("Goodhart's law: a measure that becomes a target stops being a good measure.",
     "Once people optimize for a metric, the metric loses its meaning.",
     "Leading indicators predict outcomes; lagging indicators confirm them.",
     "Bees communicate food locations with a waggle dance."),
    ("Write-ahead logging makes databases durable: changes hit the log before the data pages.",
     "A WAL records every change first so a crash can be replayed to a consistent state.",
     "B-tree indexes keep keys sorted so range scans read contiguous pages.",
     "The violin's sound comes from bowed strings vibrating a hollow body."),
    ("Confirmation bias leads people to favor evidence that supports what they already believe.",
     "We notice and remember facts that agree with our prior views and discount the rest.",
     "Anchoring makes the first number we hear skew later estimates.",
     "Granite forms from slowly cooled magma deep underground."),
    ("Amdahl's law: speedup from parallelism is capped by the serial fraction of the work.",
     "No number of processors can beat the portion of a program that must run sequentially.",
     "GPUs excel at data-parallel work with thousands of simple cores.",
     "Coffee's bitterness comes partly from chlorogenic acid breakdown."),
    ("Regression to the mean: extreme measurements tend to be followed by more ordinary ones.",
     "An unusually high or low result is usually followed by one closer to average.",
     "Correlation does not imply causation; a confounder can drive both variables.",
     "Penguins huddle to conserve heat during Antarctic winters."),
]
ANALOGIES = [  # E4's cross-domain pairs, now note-vs-note
    ("Preferential attachment drives citation inequality.",
     "Matthew effect in scientific reward. Eminent scientists receive disproportionate credit."),
    ("Simulated annealing escapes local minima.",
     "Metallurgical annealing relieves crystal defects. Slow cooling settles atoms."),
    ("Backpressure in streaming pipelines.",
     "Negative feedback in hormone regulation. Rising output suppresses its own production."),
    ("Exploration-exploitation tradeoff in bandits.",
     "Optimal foraging theory. Animals leave a patch when its yield falls below average."),
    ("Redundancy improves fault tolerance.",
     "Gene duplication buffers mutations. Spare copies keep function when one breaks."),
    ("Gradient descent follows the steepest slope.",
     "Water drainage follows steepest descent. Runoff takes the steepest path downhill."),
    ("Technical debt compounds like interest.",
     "Compound interest grows exponentially. Interest on interest grows fast."),
    ("Bottleneck determines system throughput.",
     "Liebig's law of the minimum. Growth is limited by the scarcest resource."),
]


def embed(texts: list[str]) -> np.ndarray:
    body = json.dumps({"input": texts}).encode()
    request = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        data = sorted(json.load(response)["data"], key=lambda d: d["index"])
    vectors = np.array([item["embedding"] for item in data])
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def cosines(pairs: list[tuple[str, str]]) -> list[float]:
    left = embed([a for a, _ in pairs])
    right = embed([b for _, b in pairs])
    return [float(x) for x in np.sum(left * right, axis=1)]


scores = {
    "duplicate": cosines([(q[0], q[1]) for q in QUADS]),
    "related": cosines([(q[0], q[2]) for q in QUADS]),
    "unrelated": cosines([(q[0], q[3]) for q in QUADS]),
    "analogy": cosines(ANALOGIES),
}
for name, values in scores.items():
    print(f"{name:9} min={min(values):.3f} median={np.median(values):.3f} "
          f"max={max(values):.3f} n={len(values)}")
non_dup_max = max(max(scores[k]) for k in ("related", "unrelated", "analogy"))
dup_min = min(scores["duplicate"])
print(f"gap = min(duplicate) - max(non-duplicate) = {dup_min:.3f} - {non_dup_max:.3f} "
      f"= {dup_min - non_dup_max:+.3f}")
sys.exit(0 if dup_min > non_dup_max else 1)
