# L2. Hypothesis: under langgraph 1.2.1, a graph shaped like ResearchState
# (TypedDict with messages: Annotated[list[AnyMessage], add_messages]),
# compiled with MemorySaver and invoked once on a fresh thread with nodes that
# return messages without ids, stores at least one message without an id in
# its final checkpoint; under 1.2.22 every stored message has an id.
# Falsifier: 1.2.1 also gives every stored message an id.
# Deterministic; no seed. Network only for package install (PyPI).
from typing import Annotated, TypedDict
import langgraph, importlib.metadata as md
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

class S(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]

def a(_: S): return {"messages": [AIMessage(content="plan", tool_calls=[{"name": "shell", "args": {}, "id": "c1"}])]}
def b(_: S): return {"messages": [ToolMessage(content="ok", tool_call_id="c1"), AIMessage(content="done")]}

g = StateGraph(S); g.add_node("a", a); g.add_node("b", b)
g.add_edge(START, "a"); g.add_edge("a", "b"); g.add_edge("b", END)
graph = g.compile(checkpointer=MemorySaver())
cfg = {"configurable": {"thread_id": "t1"}}
out = graph.invoke({"messages": [HumanMessage(content="q")]}, cfg)
stored = graph.get_state(cfg).values["messages"]
print("langgraph", md.version("langgraph"), "core", md.version("langchain-core"), "channel", type(graph.channels["messages"]).__name__)
print("returned_ids", [bool(m.id) for m in out["messages"]], "stored_ids", [bool(m.id) for m in stored], "count", len(stored))
