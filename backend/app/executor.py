import re
from time import perf_counter

from .provider import ProviderError
from .schemas import TraceStep


def execute(question, result, retriever, provider):
    if result.plan.route == "synthesis":
        result.stop_reason = "synthesis_pending"
        return result

    passages = []
    for step in result.plan.steps:
        local = step == "retrieve_top_3"
        trace = TraceStep(sequence=len(result.trace) + 1, component=step, reason=result.plan.reason,
                          model=None if local else provider.models["small"], status="completed",
                          elapsed_ms=0, usage_source="local" if local else "unknown",
                          cost_usd=0 if local else None)
        start = perf_counter()
        try:
            if local:
                if retriever is None:
                    raise ValueError("Index unavailable")
                passages = retriever.search(question)
            else:
                if not provider.key:
                    raise ProviderError("Configure GROQ_API_KEY in the backend environment.")
                result.totals.provider_calls += 1
                result.totals.cost_usd = None
                completion = provider.generate(question, passages)
                trace.input_tokens = completion.input_tokens
                trace.output_tokens = completion.output_tokens
                if completion.input_tokens is not None and completion.output_tokens is not None:
                    trace.usage_source = "provider"
                cited_ids = set(re.findall(r"\[([A-Z]+-\d+)\]", completion.text))
                if passages and completion.text != "The handbook does not provide this information.":
                    if not cited_ids or cited_ids.difference(p.section_id for p in passages):
                        raise ProviderError("The provider returned a handbook answer without valid citations.")
                result.citations = [p for p in passages if p.section_id in cited_ids]
                result.answer = completion.text
        except Exception as exc:
            trace.status = "failed"
            result.status = "error"
            result.stop_reason = "execution_failed"
            result.error = (str(exc) if isinstance(exc, ProviderError) else
                            "Retrieval failed. Rebuild the handbook index and restart the API."
                            if local else "Generation failed.")
            return result
        finally:
            trace.elapsed_ms = (perf_counter() - start) * 1000
            result.trace.append(trace)
    result.status = "answered"
    result.stop_reason = "answer_complete"
    return result
