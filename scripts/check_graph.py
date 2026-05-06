import sys; sys.path.insert(0,'.')
# Test LangGraph compile
from backend.agents.graph import build_graph
g = build_graph()
compiled = g.compile()
print("LangGraph compiled OK, nodes:", list(compiled.get_graph().nodes.keys()))
