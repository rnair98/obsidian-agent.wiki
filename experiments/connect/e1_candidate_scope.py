"""Hypothesis: removing the tag-domain prefilter retains >=6/8 E9 planted pairs within 288 candidates. Falsifier: fewer than six, more than 288 candidates, invalid saved evidence or failed cleanup. Bias challenged: tags look like domains but topic labels are not proof of cross-field structure. Uses local embeddings and a saved judgment; no new model API call. Run from repo root: uv run --frozen python -I SCRIPT MODEL.gguf"""

import hashlib
import importlib.metadata
import json
from pathlib import Path
import random
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

repo = Path.cwd()
sys.path.insert(0, str(repo))
from app.core.settings import settings
from app.engine.backends.inprocess import InProcessFilesystemBackend
from app.engine.frontmatter import join_frontmatter
from app.engine.obsidian import ObsidianVaultOperations
from app.engine.similarity import SimilarityIndex, http_embedder
from app.engine.vaults import VaultLayout
from app.engine.workspace import build_workspace_session

fixture = repo / ".wiki/experiments/embedding-retrieval/e9_holdout.json"
saved_path = repo / ".wiki/experiments/embedding-retrieval/e9_judgment.json"
data = json.loads(fixture.read_text())
saved = json.loads(saved_path.read_text())
assert hashlib.sha256(fixture.read_bytes()).hexdigest() == saved["corpus_sha256"]
notes = {note["id"]: note for note in data["notes"]}
planted = {frozenset(pair) for pair in data["planted"]}
model = Path(sys.argv[1])
assert (
    hashlib.sha256(model.read_bytes()).hexdigest()
    == "c5d2302edc429f679642433b9f96dd217799727a06e675abef3b40a79f5e1589"
)
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
receipt = {
    "fixture_sha256": saved["corpus_sha256"],
    "sqlite_vec": importlib.metadata.version("sqlite-vec"),
    "model_calls": 0,
}
assert receipt["sqlite_vec"] == "0.1.10a4+cercova.1"
with tempfile.TemporaryDirectory(
    prefix="obsidian-released-vault-", dir="/tmp"
) as directory:
    root = Path(directory).resolve()
    with (root / "embedding.log").open("w") as log:
        server = subprocess.Popen(
            [
                shutil.which("llama-server"),
                "-m",
                str(model),
                "--embedding",
                "--pooling",
                "cls",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        old_url = settings.EMBEDDING_URL
        try:
            deadline = time.monotonic() + 90
            while True:
                assert server.poll() is None, (root / "embedding.log").read_text()[
                    -2000:
                ]
                try:
                    with urllib.request.urlopen(
                        f"http://127.0.0.1:{port}/health", timeout=1
                    ) as response:
                        if response.status == 200:
                            break
                except OSError:
                    pass
                assert time.monotonic() < deadline, "embedding startup timeout"
                time.sleep(0.2)
            settings.EMBEDDING_URL = f"http://127.0.0.1:{port}/v1/embeddings"
            backend = InProcessFilesystemBackend(root / "vault")
            assets = InProcessFilesystemBackend(root / "assets")
            backend.mkdir("notes")
            for note_id, note in notes.items():
                body = note["body"]
                for a, b in data["links"]:
                    if a == note_id:
                        body += f"\n[Related](/notes/{b}.md)\n"
                backend.write_text(
                    Path("notes") / f"{note_id}.md",
                    join_frontmatter(
                        {
                            "type": "Zettel",
                            "title": note["title"],
                            "tags": [note["domain"]],
                        },
                        body,
                    ),
                )
            before = {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (root / "vault/notes").glob("*.md")
            }
            layout = VaultLayout(
                backend, Path("."), Path("notes"), Path("outputs"), Path(".memories")
            )
            vault = ObsidianVaultOperations(layout)
            index = SimilarityIndex(
                vault, assets, http_embedder(settings.EMBEDDING_URL)
            )
            neighbors = {n: set() for n in notes}
            for n in notes:
                for linked in vault.links(path=Path("notes") / f"{n}.md"):
                    neighbors[n].add(linked.stem)
                    neighbors[linked.stem].add(n)
            candidates = set()
            for x in sorted(notes):
                properties = vault.properties(path=Path("notes") / f"{x}.md")
                query = f"{properties.data['title']}. {properties.body}"[:1500]
                for path, score in index.similar(query):
                    y = path.stem
                    near = y in neighbors[x] or any(
                        (y in neighbors[m] for m in neighbors[x])
                    )
                    if x != y and (not near):
                        candidates.add(frozenset((x, y)))
            assert len(candidates & planted) >= 6 and len(candidates) <= 288
            ids = sorted(notes)
            random.Random(42).shuffle(ids)
            inverse = {f"n{i:03}": n for i, n in enumerate(ids)}
            pairs = []
            for bridge in saved["judgment"]["bridges"]:
                a, b = (inverse[bridge["a"]], inverse[bridge["b"]])
                pair = frozenset((a, b))
                assert len(pair) == 2 and pair in candidates and (pair not in pairs)
                assert bridge["evidence_a"] in notes[a]["body"]
                assert bridge["evidence_b"] in notes[b]["body"]
                pairs.append(pair)
            assert len(set(pairs) & planted) >= 6
            session = build_workspace_session(assets, layout)
            first = sorted(notes)[0]
            query = notes[first]["title"] + ". " + notes[first]["body"]
            result = session.run("vault similar " + shlex.quote(query))
            assert result.exit_code == 0 and "/vault/notes/" in result.stdout, result
            a, b = data["links"][0]
            linked = session.run(f"vault links /vault/notes/{a}.md")
            backlink = session.run(f"vault backlinks /vault/notes/{b}.md")
            assert linked.exit_code == backlink.exit_code == 0
            assert f"/vault/notes/{b}.md" in linked.stdout
            assert f"/vault/notes/{a}.md" in backlink.stdout
            after = {
                p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (root / "vault/notes").glob("*.md")
            }
            assert before == after
            assert not list((root / "vault").rglob("*.sqlite"))
            assert (
                index.db_file.is_relative_to(root / "assets")
                and index.db_file.is_file()
            )
            receipt.update(
                notes=len(notes),
                candidate_pairs=len(candidates),
                planted_retained=len(candidates & planted),
                saved_judgment_hits=len(set(pairs) & planted),
                valid_quotes=2 * len(pairs),
                public_commands=["vault similar", "vault links", "vault backlinks"],
                vault_unchanged=True,
                index_outside_vault=True,
            )
        finally:
            settings.EMBEDDING_URL = old_url
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=10)
assert not root.exists() and server.poll() is not None
receipt.update(vault_and_index_removed=True, embedding_server_stopped=True)
Path("/private/tmp/connect-candidate-scope.json").write_text(
    json.dumps(receipt, indent=2) + "\n"
)
print(json.dumps(receipt, indent=2))
