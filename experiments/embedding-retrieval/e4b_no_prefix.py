"""E4b (E4 without the query prefix). Hypothesis: bge-small-en-v1.5 (GGUF f16, CLS pooling, llama-server) ranks the
planted cross-domain duplicate first for >= 6 of E3's 8 pairs (top-1 recall >= 75%).
Falsifier: top-1 recall <= 38% (E3's substring baseline). Secondary: top-3 recall.
Corpus: the 8 existing notes plus 20 distractors from E3; each new note's title + tags is the
query with bge's query prefix; each existing note embeds title + body. Cosine, numpy only.
Bias: the experimenter wrote the fixture; the other 7 pair targets are the hard distractors."""
import json
import sys
import urllib.request

import numpy as np

URL = "http://127.0.0.1:18931/v1/embeddings"
QUERY_PREFIX = ""  # E4b: runtime form, no prefix; title + tags as in E4
PAIRS = [
    ("Preferential attachment drives citation inequality", ["network-science"],
     "Matthew effect in scientific reward",
     "Eminent scientists receive disproportionate credit; cumulative advantage."),
    ("Simulated annealing escapes local minima", ["optimization"],
     "Metallurgical annealing relieves crystal defects",
     "Slow cooling lets atoms settle into a low-energy lattice."),
    ("Backpressure in streaming pipelines", ["distributed-systems"],
     "Negative feedback in hormone regulation",
     "Rising output suppresses its own production."),
    ("Exploration-exploitation tradeoff in bandits", ["machine-learning"],
     "Optimal foraging theory",
     "Animals leave a patch when its yield falls below the habitat average."),
    ("Redundancy improves fault tolerance", ["reliability"],
     "Gene duplication buffers mutations",
     "Spare gene copies keep function when one copy breaks."),
    ("Gradient descent follows the steepest slope", ["machine-learning"],
     "Water drainage follows steepest descent",
     "Runoff takes the locally steepest path downhill."),
    ("Technical debt compounds like interest", ["software"],
     "Compound interest grows exponentially",
     "Interest earned on interest yields exponential growth."),
    ("Bottleneck determines system throughput", ["operations"],
     "Liebig's law of the minimum",
     "Growth is limited by the scarcest resource, not total resources."),
]
DISTRACTORS = [f"Unrelated note {i}. Filler text about cooking." for i in range(20)]


def embed(texts: list[str]) -> np.ndarray:
    body = json.dumps({"input": texts}).encode()
    request = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        data = json.load(response)["data"]
    vectors = np.array([item["embedding"] for item in sorted(data, key=lambda d: d["index"])])
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


corpus = embed([f"{title}. {body}" for *_, title, body in PAIRS] + DISTRACTORS)
queries = embed([QUERY_PREFIX + f"{title}. {' '.join(tags)}" for title, tags, *_ in PAIRS])
scores = queries @ corpus.T
top1 = top3 = 0
for i, (title, *_rest) in enumerate(PAIRS):
    ranking = list(np.argsort(-scores[i]))
    rank = ranking.index(i) + 1
    top1 += rank == 1
    top3 += rank <= 3
    best = ranking[0]
    print(f"rank={rank} cos={scores[i, i]:.3f} best={best} {title!r}")
print(f"top1={top1}/8={top1 / 8:.0%} top3={top3}/8={top3 / 8:.0%}")
sys.exit(0 if top1 >= 6 else 1)
