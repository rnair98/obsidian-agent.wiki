"""E3. Hypothesis: ObsidianVaultOperations.search (substring line scan) recalls < 60% of
planted cross-domain duplicate pairs when an agent queries each word (>=5 chars) of the new
note's title and tags. Falsifier: recall >= 60%.
Fixture is hand-written by the experimenter (bias: author chose the paraphrases). No randomness."""
import re
import sys
import tempfile
from pathlib import Path

from app.engine.backends.inprocess import InProcessFilesystemBackend
from app.engine.obsidian import ObsidianVaultOperations
from app.engine.vaults import VaultLayout, ensure_vault_layout

# (new title, new tags, existing slug, existing title, existing tags, existing body)
PAIRS = [
    ("Preferential attachment drives citation inequality", ["network-science"],
     "matthew-effect", "Matthew effect in scientific reward", ["sociology"],
     "Eminent scientists receive disproportionate credit; cumulative advantage."),
    ("Simulated annealing escapes local minima", ["optimization"],
     "metal-annealing", "Metallurgical annealing relieves crystal defects", ["materials"],
     "Slow cooling lets atoms settle into a low-energy lattice."),
    ("Backpressure in streaming pipelines", ["distributed-systems"],
     "hormone-feedback", "Negative feedback in hormone regulation", ["physiology"],
     "Rising output suppresses its own production."),
    ("Exploration-exploitation tradeoff in bandits", ["machine-learning"],
     "optimal-foraging", "Optimal foraging theory", ["ecology"],
     "Animals leave a patch when its yield falls below the habitat average."),
    ("Redundancy improves fault tolerance", ["reliability"],
     "gene-duplication", "Gene duplication buffers mutations", ["biology"],
     "Spare gene copies keep function when one copy breaks."),
    ("Gradient descent follows the steepest slope", ["machine-learning"],
     "drainage", "Water drainage follows steepest descent", ["hydrology"],
     "Runoff takes the locally steepest path downhill."),
    ("Technical debt compounds like interest", ["software"],
     "compound-interest", "Compound interest grows exponentially", ["finance"],
     "Interest earned on interest yields exponential growth."),
    ("Bottleneck determines system throughput", ["operations"],
     "liebig-minimum", "Liebig's law of the minimum", ["agronomy"],
     "Growth is limited by the scarcest resource, not total resources."),
]
DISTRACTORS = [f"Unrelated note {i}" for i in range(20)]


def note(title, tags, body):
    return f"---\ntype: Zettel\ntitle: {title}\ntags: [{', '.join(tags)}]\n---\n# {title}\n{body}\n"


with tempfile.TemporaryDirectory() as tmp:
    for _, _, slug, title, tags, body in PAIRS:
        Path(tmp, f"{slug}.md").write_text(note(title, tags, body))
    for i, title in enumerate(DISTRACTORS):
        Path(tmp, f"distractor-{i}.md").write_text(note(title, ["misc"], "Filler text about cooking."))
    ops = ObsidianVaultOperations(ensure_vault_layout(VaultLayout(
        backend=InProcessFilesystemBackend(base_path=tmp), root=Path("."),
        notes_dir=Path("notes"), outputs_dir=Path("outputs"), memories_dir=Path(".memories"),
    )))
    found = 0
    for new_title, new_tags, slug, *_ in PAIRS:
        words = {w for w in re.findall(r"[a-z]+", " ".join([new_title, *new_tags]).lower()) if len(w) >= 5}
        hits = {h.path.as_posix() for w in sorted(words) for h in ops.search(w, limit=None)}
        ok = f"{slug}.md" in hits
        found += ok
        print(f"{'HIT ' if ok else 'MISS'} {new_title!r} -> {slug}  (candidates={len(hits)})")

recall = found / len(PAIRS)
print(f"recall={found}/{len(PAIRS)}={recall:.0%}")
sys.exit(0 if recall < 0.6 else 1)
