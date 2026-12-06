import os

from .documents import router as document_router
from .library import DocumentLibrary
from contextlib import asynccontextmanager
from time import perf_counter
from uuid import UUID, uuid4

from fastapi import FastAPI, Response, HTTPException
from dotenv import load_dotenv

from .classifier import MODEL_PATH, ROOT, classify, load_classifier
from .executor import execute
from .evaluation import router as evaluation_router
from .accounting import Settings
from .store import Store
from .provider import GroqProvider
from .retrieval import INDEX, Retriever, load_encoder
from .policy import plan_query
from .schemas import ComparisonRequest, ComparisonResponse, QueryRequest, QueryResponse, Totals, TraceStep


def create_app(model_path=MODEL_PATH, index_path=INDEX, retriever=None, provider=None, db_path=None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app):
        app.state.classifier = load_classifier(model_path)
        load_dotenv(ROOT / ".env")
        app.state.settings = Settings.load()
        app.state.store = Store(db_path or model_path.parent / "runs.sqlite3")
        app.state.library = DocumentLibrary(app.state.store.path.with_name("uploads.sqlite3"))
        app.state.upload_limit = int(os.getenv("UPLOAD_MAX_BYTES", "2097152"))
        app.state.provider = provider or GroqProvider()
        app.state.retriever = retriever
        if retriever is None and index_path.is_file():
            app.state.retriever = Retriever(index_path, load_encoder(offline=True))
        yield

    service = FastAPI(title="NeuroRoute", lifespan=lifespan)
    service.include_router(evaluation_router)
    service.include_router(document_router)

    def run_query(request: QueryRequest, run: bool) -> QueryResponse:
        start = perf_counter()
        prediction = classify(service.state.classifier, request.question)
        classified = perf_counter()
        plan = plan_query(request.question, prediction, request.mode, service.state.settings, request.corpus)
        planned = perf_counter()
        trace = [
            TraceStep(sequence=1, component="classifier", model="tfidf-logreg-v1",
                      reason="estimate_query_work", status="completed", usage_source="local",
                      cost_usd=0, elapsed_ms=(classified - start) * 1000),
            TraceStep(sequence=2, component="policy", reason=plan.reason, status="completed",
                      usage_source="local", cost_usd=0, elapsed_ms=(planned - classified) * 1000),
        ]
        result = QueryResponse(request_id=uuid4(), status="planned", prediction=prediction, mode=request.mode,
                             plan=plan, trace=trace, stop_reason="planning_complete",
                             totals=Totals(elapsed_ms=(perf_counter() - start) * 1000,
                                          provider_calls=0, cost_usd=0))
        if run:
            result.settings = service.state.settings.model_dump()
            result.settings.update(corpus=request.corpus, retrieval=request.retrieval)
            retriever = service.state.retriever
            if retriever is not None:
                retriever = retriever.for_request(request.corpus, request.retrieval, service.state.library,
                    service.state.settings.candidate_depth, service.state.settings.rrf_constant)
            execute(request.question, result, retriever, service.state.provider,
                    service.state.settings, start)
            result.retrieval_diagnostics = getattr(retriever, "diagnostics", {})
            result.totals.elapsed_ms = (perf_counter() - start) * 1000
            service.state.store.save(request, result)
        return result

    @service.post("/query", response_model=QueryResponse)
    def query(request: QueryRequest, response: Response, run: bool = False):
        result = run_query(request, run)
        if result.retry_after_seconds is not None:
            response.status_code = 429
            response.headers["Retry-After"] = str(result.retry_after_seconds)
        elif result.status == "error":
            response.status_code = 503
        return result

    @service.post("/compare", response_model=ComparisonResponse)
    def compare(request: ComparisonRequest):
        runs = []
        for mode in request.modes:
            result = run_query(QueryRequest(question=request.question, mode=mode, corpus=request.corpus, retrieval=request.retrieval), True)
            runs.append(result)
            if result.error and "Groq returned HTTP 429" in result.error:
                break
        return ComparisonResponse(question=request.question, runs=runs,
                                  skipped_modes=request.modes[len(runs):])

    @service.get("/history")
    def history():
        return service.state.store.recent()

    @service.get("/system")
    def system_info():
        state = service.state
        return {
            "classifier_loaded": state.classifier is not None,
            "index_loaded": state.retriever is not None,
            "models": getattr(state.provider, "models", {}),
            "settings": state.settings.model_dump(exclude={"rates"}),
        }

    @service.get("/history/{key}", response_model=QueryResponse)
    def history_detail(key: UUID):
        item = service.state.store.get(key)
        if item is None:
            raise HTTPException(404, "Unknown request")
        return item

    return service


app = create_app()
