from contextlib import asynccontextmanager
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Response
from dotenv import load_dotenv

from .classifier import MODEL_PATH, ROOT, classify, load_classifier
from .executor import execute
from .provider import GroqProvider
from .retrieval import INDEX, Retriever, load_encoder
from .policy import select_plan
from .schemas import QueryRequest, QueryResponse, Totals, TraceStep


def create_app(model_path=MODEL_PATH, index_path=INDEX, retriever=None, provider=None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app):
        app.state.classifier = load_classifier(model_path)
        load_dotenv(ROOT / ".env")
        app.state.provider = provider or GroqProvider()
        app.state.retriever = retriever
        if retriever is None and index_path.is_file():
            app.state.retriever = Retriever(index_path, load_encoder(offline=True))
        yield

    service = FastAPI(title="NeuroRoute", lifespan=lifespan)

    @service.post("/query", response_model=QueryResponse)
    def query(request: QueryRequest, response: Response, run: bool = False) -> QueryResponse:
        start = perf_counter()
        prediction = classify(service.state.classifier, request.question)
        classified = perf_counter()
        plan = select_plan(prediction)
        planned = perf_counter()
        trace = [
            TraceStep(sequence=1, component="classifier", model="tfidf-logreg-v1",
                      reason="estimate_query_work", status="completed", usage_source="local",
                      cost_usd=0, elapsed_ms=(classified - start) * 1000),
            TraceStep(sequence=2, component="policy", reason=plan.reason, status="completed",
                      usage_source="local", cost_usd=0, elapsed_ms=(planned - classified) * 1000),
        ]
        result = QueryResponse(request_id=uuid4(), status="planned", prediction=prediction,
                             plan=plan, trace=trace, stop_reason="planning_complete",
                             totals=Totals(elapsed_ms=(perf_counter() - start) * 1000,
                                          provider_calls=0, cost_usd=0))
        if run:
            execute(request.question, result, service.state.retriever, service.state.provider)
            result.totals.elapsed_ms = (perf_counter() - start) * 1000
            if result.status == "error":
                response.status_code = 503
        return result

    return service


app = create_app()
