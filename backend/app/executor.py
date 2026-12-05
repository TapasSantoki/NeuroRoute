import re
from time import perf_counter

from pydantic import ValidationError

from .accounting import reserve_charge, summarize
from .policy import budget_stop, confidence, next_steps
from .provider import ProviderError, messages_for
from .schemas import TraceStep, Verdict


def stop(result, reason, status="abstained", message=None):
    result.status = status
    result.answer_confidence = "low"
    result.stop_reason = reason
    result.error = message
    result.signals.append(reason)


def execute(question, result, retriever, provider, settings, start):
    deadline = start + settings.seconds
    if re.search(r"(?:attached|this|the uploaded) (?:audio|recording|image|screenshot|photo)", question, re.I):
        stop(result, "text_required", "clarification", "Please provide a transcript or text description.")
        return

    steps = result.plan.steps
    draft = feedback = ""
    spent = 0.0
    while steps:
        verdict = None
        for operation in steps:
            remaining = deadline - perf_counter()
            if remaining <= 0:
                stop(result, "deadline_exceeded")
                return
            local = operation == "retrieve_top_3"
            tier = "strong" if operation == "strong_draft" else "small"
            model = None if local else provider.models[tier]
            if not local:
                if not provider.key:
                    stop(result, "provider_unavailable", "error", "Configure GROQ_API_KEY.")
                    return
                rate = settings.rates.get(model)
                if rate is None:
                    stop(result, "missing_model_price", "error", f"Configure MODEL_RATES_JSON for {model}.")
                    return
                messages = messages_for(question, result.evidence, operation, draft, feedback)
                reserve = reserve_charge(messages, rate, settings.max_output)
                reason = budget_stop(result.totals.provider_calls, settings.max_calls,
                                     settings.max_usd - spent, reserve, remaining)
                if reason:
                    stop(result, reason)
                    return
            tick = perf_counter()
            trace = TraceStep(sequence=len(result.trace) + 1, component=operation, model=model,
                              reason=feedback or result.plan.reason, status="completed", elapsed_ms=0,
                              cost_usd=0 if local else None, usage_source="local" if local else "unknown")
            result.trace.append(trace)
            try:
                if local:
                    result.evidence = retriever.search(question)
                else:
                    result.totals.provider_calls += 1
                    reply = provider.complete(messages, tier, operation, remaining, settings.max_output)
                    trace.input_tokens, trace.output_tokens = reply.input_tokens, reply.output_tokens
                    if None not in (reply.input_tokens, reply.output_tokens):
                        trace.usage_source = "provider"
                        trace.cost_usd = rate.charge(reply.input_tokens, reply.output_tokens)
                    spent += reserve if trace.cost_usd is None else trace.cost_usd
                    if operation == "small_verify":
                        try:
                            verdict = Verdict.model_validate_json(reply.text)
                        except ValidationError:
                            verdict = Verdict(supported=False, reason="Malformed verification response", evidence_ids=[])
                        result.verification.append(verdict)
                    else:
                        draft = reply.text
            except TimeoutError:
                trace.status = "failed"
                stop(result, "deadline_exceeded")
                return
            except Exception as exc:
                trace.status = "failed"
                message = str(exc) if isinstance(exc, ProviderError) else f"{operation} failed."
                stop(result, "execution_failed", "error", message)
                return
            finally:
                trace.elapsed_ms = (perf_counter() - tick) * 1000
                summarize(result)
            if perf_counter() >= deadline:
                stop(result, "deadline_exceeded")
                return
            if local and result.mode == "adaptive" and not adequate(result.evidence, settings):
                stop(result, "insufficient_evidence", "clarification", "Please provide a relevant handbook passage.")
                return

        band, reason, citations = confidence(draft, result.evidence, bool(result.evidence), verdict)
        if result.plan.route != "direct" and not adequate(result.evidence, settings):
            band, reason = "low", "insufficient_evidence"
        result.signals.append(reason)
        if band != "low":
            result.answer = draft
            result.citations = citations
            result.answer_confidence = band
            result.status = "answered"
            result.stop_reason = "answer_complete"
            return
        steps = next_steps(result.plan.route, result.mode, bool(result.escalations))
        if not steps:
            stop(result, "confidence_insufficient")
            return
        feedback = verdict.reason if verdict and not verdict.supported else reason
        result.escalations.append(f"{reason}: {' -> '.join(steps)}")


def adequate(evidence, settings):
    return bool(evidence and evidence[0].similarity is not None and
                evidence[0].similarity >= settings.evidence_threshold)
