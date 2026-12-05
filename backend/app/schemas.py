from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

Route = Literal["direct", "lookup", "synthesis"]
Probability = Annotated[float, Field(ge=0, le=1)]
Operation = Literal["retrieve_top_3", "small_answer", "small_cited_answer", "strong_draft", "small_verify"]


class QueryRequest(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class Prediction(BaseModel):
    label: Route
    probability: Probability
    probabilities: dict[Route, Probability]


class RoutePlan(BaseModel):
    route: Route
    steps: list[Operation]
    reason: Literal["predicted_class", "uncertain_prediction"]
    model_call_budget: int


class TraceStep(BaseModel):
    sequence: int
    component: str
    model: str | None = None
    reason: str
    status: Literal["completed", "failed"]
    elapsed_ms: float = Field(ge=0)
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None
    usage_source: Literal["local", "provider", "estimated", "unknown"]


class Citation(BaseModel):
    document: str
    section_id: str
    title: str
    text: str


class Totals(BaseModel):
    elapsed_ms: float
    provider_calls: int
    cost_usd: float | None


class QueryResponse(BaseModel):
    request_id: UUID
    status: Literal["planned", "answered", "error"]
    error: str | None = None
    prediction: Prediction
    plan: RoutePlan
    answer: str | None = None
    citations: list[Citation] = Field(default_factory=list)
    answer_confidence: Literal["low", "medium", "high"] | None = None
    trace: list[TraceStep]
    stop_reason: Literal["planning_complete", "answer_complete", "execution_failed", "synthesis_pending"]
    totals: Totals
