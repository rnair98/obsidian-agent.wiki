"""Hypothesis: extracting stream event handling preserves the public adapter.
Falsifier: any differing result or fallback call count over 180 deterministic
worlds (seed 42, full product). No network/model calls or persistent test data.
Baseline: 3a64d97; run from app root with uv run --frozen python -I SCRIPT.
"""

import ast
import asyncio
from itertools import product
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

repo = Path.cwd()
with tempfile.TemporaryDirectory(prefix="connect-stream-") as scratch:
    os.environ["LOGS_DIR"] = str(Path(scratch) / "logs")
    sys.path.insert(0, str(repo))
    from langchain_core.messages import AIMessage
    from pydantic import BaseModel
    from app.core.settings import settings
    from app.engine.nodes.builders import agent as current
    from app.engine.agents.researcher import ResearcherOutput
    from app.engine.agents.summarizer import SummarizerOutput
    from app.engine.agents.zettelkasten import ZettelkastenOutput

    source = subprocess.check_output(
        ["git", "show", "3a64d97:app/engine/nodes/builders/agent.py"], text=True
    )
    baseline = next(
        (
            n
            for n in ast.parse(source).body
            if isinstance(n, ast.AsyncFunctionDef) and n.name == "run_agent_executor"
        )
    )
    namespace = vars(current).copy()
    exec(
        compile(
            ast.Module(body=[baseline], type_ignores=[]),
            "<baseline-stream-adapter>",
            "exec",
        ),
        namespace,
    )
    old = namespace["run_agent_executor"]
    outputs = [
        ResearcherOutput(
            research_notes=["fixture"],
            key_insights=["fixture"],
            sources=[],
            reasoning=[],
        ),
        SummarizerOutput(
            report_content="fixture", executive_summary="fixture", sources_used=[]
        ),
        ZettelkastenOutput(notes=[]),
    ]

    class UnsupportedOutput(BaseModel):
        pass

    class Boundary:
        def __init__(self, output, scenario):
            self.output, self.scenario, self.invocations = (output, scenario, 0)

        async def ainvoke(self, **kwargs):
            self.invocations += 1
            return {
                "messages": [AIMessage(content="fixture")],
                "structured_response": self.output,
            }

        async def astream(self, *, stream_mode, **kwargs):
            if self.scenario == "noise":
                for invalid in (None, ("unknown",), ("unknown", None)):
                    yield invalid
            update = {
                "messages": [AIMessage(content="fixture")],
                "structured_response": self.output,
            }
            if self.scenario == "missing":
                update = {"structured_response": self.output}
            events = [
                ("messages", (AIMessage(content="fixture"), {})),
                ("updates", {"model": update}),
            ]
            if self.scenario in ("partial", "reset"):
                later = {"messages": [AIMessage(content="fixture")]}
                if self.scenario == "reset":
                    later["structured_response"] = UnsupportedOutput()
                events.append(("updates", {"model": later}))
            for mode, data in events:
                if mode in stream_mode:
                    yield (data if len(stream_mode) == 1 else (mode, data))

    async def run(function, boundary, modes, logging):
        return await function(
            boundary,
            state={"messages": [], "topic": "fixture"},
            runtime_context=None,
            config={},
            workflow_name="fixture",
            stream_mode=modes,
            log_stream_chunks=logging,
        )

    count = 0
    for output, modes, scenario, streaming, logging in product(
        outputs,
        (["updates"], ["messages", "updates"], ["messages"]),
        ("normal", "noise", "missing", "partial", "reset"),
        (False, True),
        (False, True),
    ):
        a, b = (Boundary(output, scenario), Boundary(output, scenario))
        with patch.object(settings, "llm", SimpleNamespace(streaming=streaming)):
            left = asyncio.run(run(old, a, modes, logging))
            right = asyncio.run(run(current.run_agent_executor, b, modes, logging))
        assert left == right and a.invocations == b.invocations, (
            type(output).__name__,
            modes,
            scenario,
            streaming,
            logging,
        )
        count += 1
    assert count == 180
    print(
        f"seed=42 worlds={count} identical_results=true identical_fallback_counts=true model_calls=0"
    )
