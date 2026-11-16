from langchain_openai import ChatOpenAI

"Live synthetic acceptance: HTTP Connect, <=1 judgment, >=6/8 known pairs.\nFalsifier: route failure, more than one model request, invalid source evidence,\nsource edits, fewer than six known pairs or failed teardown. One configured\nprovider call sends synthetic E9 excerpts only. Run from the app root with\nuv run --frozen python -I SCRIPT MODEL.gguf. No real vault is touched.\n"
import hashlib
import json
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch
import urllib.request
import httpx
from fastapi.testclient import TestClient
from pydantic import SecretStr

repo = Path.cwd()
sys.path.insert(0, str(repo))
from app.core.settings import settings
from app.engine.backends.inprocess import InProcessFilesystemBackend
from app.engine.connect import ConnectReport
from app.engine.frontmatter import join_frontmatter
from app.main import app

fixture = repo / ".wiki/experiments/embedding-retrieval/e9_holdout.json"
data = json.loads(fixture.read_text())
model = Path(sys.argv[1])
assert (
    hashlib.sha256(model.read_bytes()).hexdigest()
    == "c5d2302edc429f679642433b9f96dd217799727a06e675abef3b40a79f5e1589"
)
with socket.socket() as sock:
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
requests = []
original_send = ChatOpenAI._agenerate


async def observed_send(client, *args, **kwargs):
    requests.append({"model": client.model_name})
    assert len(requests) <= 1
    return await original_send(client, *args, **kwargs)


with tempfile.TemporaryDirectory(
    prefix="connect-live-", dir="/private/tmp"
) as directory:
    root = Path(directory).resolve()
    vault = root / "vault"
    assets = InProcessFilesystemBackend(root / "assets")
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
        try:
            deadline = time.monotonic() + 90
            while True:
                assert server.poll() is None
                try:
                    with urllib.request.urlopen(
                        f"http://127.0.0.1:{port}/health", timeout=1
                    ) as response:
                        if response.status == 200:
                            break
                except OSError:
                    pass
                assert time.monotonic() < deadline
                time.sleep(0.2)
            token = "connect-synthetic-live-test-token"
            with (
                patch.object(settings.security, "workflow_token", SecretStr(token)),
                patch.object(settings.security, "local_vaults", [vault]),
                patch.object(settings, "DATABASE_URL", ""),
                patch.object(
                    settings, "EMBEDDING_URL", f"http://127.0.0.1:{port}/v1/embeddings"
                ),
                patch("app.engine.executor.assets_backend", return_value=assets),
                patch("app.engine.nodes.connect.assets_backend", return_value=assets),
                patch.object(ChatOpenAI, "_agenerate", observed_send),
            ):
                client = TestClient(app, headers={"Authorization": f"Bearer {token}"})
                request = {
                    "topic": "Find useful structural analogies across fields.",
                    "vault": {"type": "local", "path": str(vault)},
                }
                empty = client.post("/api/v1/workflows/run/connect", json=request)
                assert empty.status_code == 200, empty.text
                assert not requests
                for note in data["notes"]:
                    body = note["body"]
                    for a, b in data["links"]:
                        if a == note["id"]:
                            body += f"\n[Related](/notes/{b}.md)\n"
                    path = vault / "notes" / f"{note['id']}.md"
                    path.write_text(
                        join_frontmatter(
                            {
                                "type": "Zettel",
                                "title": note["title"],
                                "tags": [note["domain"]],
                            },
                            body,
                        )
                    )
                before = {
                    p.name: p.read_bytes() for p in (vault / "notes").glob("*.md")
                }
                response = client.post("/api/v1/workflows/run/connect", json=request)
                assert response.status_code == 200, response.text
                report = ConnectReport.model_validate_json(
                    Path(
                        response.json()["artifacts"]["connect"]["absolute_path"]
                    ).read_text()
                )
                assert len(requests) == 1
                assert before == {
                    p.name: p.read_bytes() for p in (vault / "notes").glob("*.md")
                }
                planted = {frozenset(p) for p in data["planted"]}
                pairs = {
                    frozenset((Path(s.path).stem for s in h.sources))
                    for h in report.hypotheses
                }
                hits = len(pairs & planted)
                receipt = {
                    "status": response.status_code,
                    "source_count": report.source_count,
                    "candidate_count": report.candidate_count,
                    "returned": len(pairs),
                    "known_pair_hits": hits,
                    "gate": 6,
                    "model_calls": len(requests),
                    "source_files_unchanged": True,
                    "fixture_sha256": hashlib.sha256(fixture.read_bytes()).hexdigest(),
                }
                Path("/private/tmp/connect-live-report.json").write_text(
                    report.model_dump_json(indent=2) + "\n"
                )
                Path("/private/tmp/connect-live-observation.json").write_text(
                    json.dumps(receipt, indent=2) + "\n"
                )
                print(json.dumps(receipt), flush=True)
                assert hits >= 6
        finally:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=10)
assert not root.exists() and server.poll() is not None
receipt.update(vault_and_index_removed=True, embedding_server_stopped=True)
Path("/private/tmp/connect-live-observation.json").write_text(
    json.dumps(receipt, indent=2) + "\n"
)
print("Temporary vault/index removed; embedding server stopped.", flush=True)
