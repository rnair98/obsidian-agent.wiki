"""E1. Hypothesis: with the OKF bundle at the vault root, ObsidianVaultOperations.backlinks
finds notes linking via bundle-absolute (/notes/b.md) and relative (../notes/b.md, ./b.md)
markdown links (recall), and does NOT report a note that links to a different note with the
same basename in another folder (precision).
Falsifier: any expected linker missing, or any non-linker reported."""
import sys
import tempfile
from pathlib import Path

from app.engine.backends.inprocess import InProcessFilesystemBackend
from app.engine.obsidian import ObsidianVaultOperations
from app.engine.vaults import VaultLayout, ensure_vault_layout

FILES = {
    "notes/b.md": "---\ntype: Zettel\n---\ntarget\n",
    "topics/b.md": "---\ntype: Zettel\n---\nsame basename, different concept\n",
    "notes/abs.md": "see [b](/notes/b.md)\n",
    "topics/rel_up.md": "see [b](../notes/b.md)\n",
    "notes/rel_dot.md": "see [b](./b.md)\n",
    "notes/collide.md": "see [other b](/topics/b.md)\n",
}
EXPECTED = {"notes/abs.md", "topics/rel_up.md", "notes/rel_dot.md"}

with tempfile.TemporaryDirectory() as tmp:
    for rel, text in FILES.items():
        p = Path(tmp, rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    layout = ensure_vault_layout(VaultLayout(
        backend=InProcessFilesystemBackend(base_path=tmp), root=Path("."),
        notes_dir=Path("notes"), outputs_dir=Path("outputs"), memories_dir=Path(".memories"),
    ))
    got = {p.as_posix() for p in ObsidianVaultOperations(layout).backlinks(path="notes/b.md")}

print("expected:", sorted(EXPECTED))
print("got:     ", sorted(got))
print("missing: ", sorted(EXPECTED - got))
print("spurious:", sorted(got - EXPECTED))
sys.exit(0 if got == EXPECTED else 1)
