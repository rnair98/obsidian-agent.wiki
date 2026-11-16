"""Independent E8a disturbance: actual SimilarityIndex with artificial id titles.

Hypothesis: title.body and runtime float32 sqlite-vec retrieval retain the E8a
gate: ceil(5/7 * planted) pairs in the union of top-eight candidates.
Falsifier: fewer pairs on either corpus. The notes use their synthetic ids as
filenames/titles; real descriptive titles and arbitrary caller queries remain
uncovered. Queries exactly match each stored title.body representation.
Usage: python -I e8_runtime_replication.py CORPUS.py PORT
"""
import ast
import json
import math
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
from app.engine.backends.inprocess import InProcessFilesystemBackend
from app.engine.obsidian import ObsidianVaultOperations
from app.engine.similarity import SimilarityIndex, http_embedder
from app.engine.vaults import VaultLayout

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
    target = links if (a[0], b[0]) == tuple(constants["LINKED_ANALOGY"]) else planted
    target.add(pair)
for anchor, related, unrelated in constants["TRIPLES"]:
    for note in (anchor, related, unrelated):
        notes[note[0]] = note[1:]
    links.add(frozenset((anchor[0], related[0])))
neighbors = {n: {m for pair in links if n in pair for m in pair if m != n} for n in notes}
candidates = set()
with tempfile.TemporaryDirectory(prefix="e8-runtime-") as directory:
    root = Path(directory)
    backend = InProcessFilesystemBackend(base_path=root / "vault")
    assets = InProcessFilesystemBackend(base_path=root / "assets")
    backend.mkdir("notes")
    for note_id, (_, body) in notes.items():
        backend.write_text(Path("notes") / f"{note_id}.md", body)
    layout = VaultLayout(backend, Path("."), Path("notes"), Path("outputs"), Path(".memories"))
    index = SimilarityIndex(
        ObsidianVaultOperations(layout), assets,
        http_embedder(f"http://127.0.0.1:{port}/v1/embeddings"),
    )
    for x in sorted(notes):
        for result, score in index.similar(f"{x}. {notes[x][1]}"):
            y = result.stem
            near = y in neighbors[x] or any(y in neighbors[m] for m in neighbors[x])
            if x != y and notes[x][0] != notes[y][0] and not near:
                candidates.add(frozenset((x, y)))
hits = len(planted & candidates)
gate = math.ceil(5 * len(planted) / 7)
print(json.dumps({
    "disturbance": "runtime SimilarityIndex, artificial id titles, title.body queries",
    "corpus": path.name,
    "notes": len(notes), "candidate_pairs": len(candidates),
    "planted": len(planted), "available": hits, "gate": gate,
    "missing": sorted(sorted(pair) for pair in planted - candidates),
    "linked_analogy_excluded": frozenset(constants["LINKED_ANALOGY"]) not in candidates,
}, sort_keys=True))
sys.exit(0 if hits >= gate else 1)
