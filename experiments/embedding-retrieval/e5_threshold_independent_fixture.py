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
# anchor, duplicate (same claim reworded), related (same topic, different claim), unrelated
QUADS = [  # replay fixture: duplicates share few words with the anchor; related share many
    ("TCP slow start doubles the congestion window every round trip until loss occurs.",
     "A new connection ramps its sending rate exponentially per RTT until a packet is dropped.",
     "TCP congestion avoidance grows the congestion window by one segment every round trip after loss occurs.",
     "Oak trees can live for more than a thousand years."),
    ("Vaccines train the immune system by exposing it to a harmless piece of a pathogen.",
     "Inoculation teaches the body's defenses to recognize a germ using an inert fragment.",
     "Vaccines can wane, so the immune system may need booster exposure to the pathogen years later.",
     "Bitcoin blocks are mined roughly every ten minutes."),
    ("Inflation erodes the purchasing power of cash held over time.",
     "Money sitting idle buys less each year as prices climb.",
     "Inflation over time is measured by tracking the price of a fixed basket of goods held constant.",
     "The Great Wall of China is visible in many photographs."),
    ("Plate tectonics explains earthquakes as stress released where crustal plates meet.",
     "Quakes happen when strain built up at boundaries between moving slabs of the lithosphere suddenly lets go.",
     "Plate tectonics explains mountains as crust folded where crustal plates meet and collide.",
     "A sonnet has fourteen lines."),
    ("Garbage collection frees memory that the program can no longer reach.",
     "The runtime automatically reclaims heap objects once no live reference points to them.",
     "Garbage collection pauses the program while it scans memory, which can hurt latency.",
     "Basil grows best in warm, sunny weather."),
    ("Dunbar's number suggests humans can maintain about 150 stable social relationships.",
     "People have a cognitive ceiling of roughly a hundred and fifty meaningful acquaintances.",
     "Dunbar's number derives from the size of the primate neocortex relative to social group size.",
     "Saturn's rings are made mostly of ice."),
    ("Opportunity cost is the value of the best alternative you give up when you choose.",
     "Picking one option means forgoing what the next-best choice would have earned you.",
     "Sunk cost is value already spent that you cannot recover, no matter what you choose.",
     "Jellyfish have no brain or heart."),
    ("Antibiotic resistance spreads because surviving bacteria pass on resistance genes.",
     "Microbes that live through a drug course hand down the traits that let them survive it.",
     "Antibiotic overuse in livestock spreads resistance genes to bacteria in the environment.",
     "The Eiffel Tower was finished in 1889."),
    ("Mutexes prevent two threads from modifying shared data at the same time.",
     "A lock ensures only one execution context touches a critical section at once.",
     "Deadlock happens when two threads each hold a mutex the other thread needs to modify shared data.",
     "Kangaroos cannot walk backwards easily."),
    ("Photosynthesis in leaves turns sunlight, water, and carbon dioxide into sugar.",
     "Green plants build glucose from light, H2O, and CO2.",
     "Leaves change color in autumn when photosynthesis stops and chlorophyll in leaves breaks down.",
     "Chess was played in India over a thousand years ago."),
    ("Load balancers spread incoming requests across many servers to avoid overload.",
     "Traffic is fanned out over a fleet of backends so no single machine gets swamped.",
     "Load balancers run health checks on servers and stop sending requests to failed servers.",
     "Honey never spoils if sealed."),
    ("Diminishing returns: each extra unit of input yields a smaller gain in output.",
     "Adding more of a resource keeps helping, but by less and less each time.",
     "Economies of scale: each extra unit of output costs less to produce as input grows.",
     "Owls can rotate their heads about 270 degrees."),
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
