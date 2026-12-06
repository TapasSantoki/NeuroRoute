import json
import os

from pydantic import BaseModel, ConfigDict, Field

from .policy import EVIDENCE_THRESHOLD, ROUTING_THRESHOLD

DEFAULT_RATES = {"openai/gpt-oss-20b": (0.17, 0.36), "openai/gpt-oss-120b": (0.33, 0.71)}


class Rate(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    input: float = Field(ge=0)
    output: float = Field(ge=0)

    def charge(self, inputs, outputs):
        return (inputs * self.input + outputs * self.output) / 1_000_000


class Settings(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    max_calls: int = Field(default=4, ge=0, le=4)
    max_usd: float = Field(default=.02, ge=0)
    seconds: float = Field(default=25, gt=0)
    max_output: int = Field(default=1024, gt=0, le=4096)
    rates: dict[str, Rate]
    currency: str = "USD"
    policy_version: str = "scoped-evidence-v6"
    retrieval_version: str = "bm25-rrf-v1"
    candidate_depth: int = Field(default=8, ge=3, le=50)
    rrf_constant: int = Field(default=60, ge=1, le=1000)
    routing_threshold: float = ROUTING_THRESHOLD
    evidence_threshold: float = EVIDENCE_THRESHOLD

    @classmethod
    def load(cls):
        pairs = DEFAULT_RATES | json.loads(os.getenv("MODEL_RATES_JSON", "{}"))
        rates = {model: Rate(input=a, output=b) for model, (a, b) in pairs.items()}
        return cls(rates=rates, candidate_depth=os.getenv("RETRIEVAL_CANDIDATES", 8),
                   rrf_constant=os.getenv("RRF_CONSTANT", 60), max_calls=os.getenv("MAX_MODEL_CALLS", 4),
                   max_usd=os.getenv("MAX_REQUEST_USD", .02), seconds=os.getenv("REQUEST_TIMEOUT_SECONDS", 25))


def reserve_charge(messages, rate, output_limit, response_format=None):
    # A UTF-8 byte per input token is a conservative estimate for these byte-BPE models.
    # Include chat wrappers, then reserve the entire completion allowance.
    input_bound = 256 + sum(len(m["content"].encode("utf8")) + 32 for m in messages)
    if response_format:
        input_bound += len(json.dumps(response_format).encode("utf8"))
    return rate.charge(input_bound, output_limit)


def summarize(result):
    calls = [s for s in result.trace if s.usage_source != "local"]
    for field in ("input_tokens", "output_tokens", "cost_usd"):
        values = [getattr(step, field) for step in calls]
        setattr(result.totals, field, None if None in values else sum(values))
