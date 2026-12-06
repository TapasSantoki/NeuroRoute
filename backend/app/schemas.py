from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

Mode = Literal["adaptive", "always_small", "always_strong", "baseline"]
Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
Route = Literal["direct", "lookup", "synthesis"]
Probability = Annotated[float, Field(ge=0, le=1)]
Operation = Literal["retrieve_top_3", "small_answer", "strong_answer", "small_cited_answer", "strong_draft", "small_verify", "calculator"]


class CorpusSelection(BaseModel):
    corpus: Literal["handbook", "uploads"] = "handbook"
    retrieval: Literal["dense", "hybrid"] = "hybrid"


class QueryRequest(CorpusSelection):
    mode: Mode = "adaptive"
    case_id: str | None = Field(default=None, max_length=160)
    question: Question


class Prediction(BaseModel):
    label: Route
    probability: Probability
    probabilities: dict[Route, Probability]


class PlannerDecisions(BaseModel):
    complexity: Literal["low", "moderate", "high"]
    needs_retrieval: bool
    needs_tool: bool
    modality: Literal["text", "image", "audio"]
    needs_verification: bool
    max_provider_calls: int
    max_cost_usd: float
    deadline_seconds: float
    max_output_tokens_per_call: int
    reasons: list[str]


class RoutePlan(BaseModel):
    decisions: PlannerDecisions | None = None
    route: Route | Literal["calculator", "clarification"]
    steps: list[Operation]
    reason: Literal["predicted_class", "uncertain_prediction", "fixed_baseline", "arithmetic_requested", "text_required", "missing_subject", "public_fact", "source_requested"]
    model_call_budget: int


class TraceStep(BaseModel):
    completion: str | None = None
    validation: str | None = None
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
    source_scope: str | None = None
    document_id: str | None = None
    page: int | None = None
    corpus_version: str | None = None
    similarity: float | None = None
    document: str
    section_id: str
    title: str
    text: str


class Totals(BaseModel):
    input_tokens: int | None = 0
    output_tokens: int | None = 0
    elapsed_ms: float
    provider_calls: int
    cost_usd: float | None


class GroundedDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["answered", "insufficient_evidence"]
    answer: str
    evidence_ids: list[str]


class Verdict(BaseModel):
    model_config = ConfigDict(extra="forbid")
    supported: bool = Field(strict=True)
    reason: str = Field(min_length=1)
    evidence_ids: list[str]


class QueryResponse(BaseModel):
    retry_after_seconds: int | None = None
    retrieval_diagnostics: dict = Field(default_factory=dict)
    mode: Mode = "adaptive"
    evidence: list[Citation] = Field(default_factory=list)
    verification: list[Verdict] = Field(default_factory=list)
    escalations: list[str] = Field(default_factory=list)
    signals: list[str] = Field(default_factory=list)
    settings: dict = Field(default_factory=dict)
    request_id: UUID
    status: Literal["planned", "answered", "error", "abstained", "clarification"]
    error: str | None = None
    prediction: Prediction
    plan: RoutePlan
    answer: str | None = None
    citations: list[Citation] = Field(default_factory=list)
    answer_confidence: Literal["low", "medium", "high"] | None = None
    trace: list[TraceStep]
    stop_reason: str
    totals: Totals


class ComparisonRequest(CorpusSelection):
    question: Question
    modes: list[Mode] = Field(min_length=2, max_length=4)

    @field_validator("modes")
    @classmethod
    def validate_modes(cls, modes):
        if "adaptive" not in modes or len(set(modes)) != len(modes):
            raise ValueError("Choose adaptive and at least one distinct fixed mode.")
        return modes


class ComparisonResponse(BaseModel):
    question: str
    runs: list[QueryResponse]
    skipped_modes: list[Mode]
