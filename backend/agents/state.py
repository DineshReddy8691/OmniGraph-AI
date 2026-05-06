from typing import TypedDict, Annotated
import operator


class AgentState(TypedDict):
    query: str
    document_ids: list[str] | None
    retrieved_docs: list[dict]
    relevance_scores: list[float]
    needs_web_search: bool
    web_results: list[dict]
    agent_response: str
    citations: list[str]
    sources: list[dict]
    verification_passed: bool
    verification_reason: str
    hitl_required: bool
    cost_estimate: float
    tokens_used: int
    iteration_count: Annotated[int, operator.add]
    route: str  # document_research | data_analysis | direct_answer
    error: str | None
