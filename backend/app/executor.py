import json
from collections import deque
from time import perf_counter

from pydantic import ValidationError

from .calculator import calculate
from .accounting import reserve_charge, summarize
from .policy import adequate, budget_stop, confidence, next_steps
from .grounding import scoped_passages
from .provider import RateLimitError, StructuredOutputError, ProviderError, ProviderTimeout, messages_for, output_format
from .schemas import GroundedDraft, TraceStep, Verdict


def stop(result, reason, status="abstained", message=None):
    result.status = status
    result.answer_confidence = "low"
    result.stop_reason = reason
    result.error = message
    result.signals.append(reason)


def execute(question, result, retriever, provider, settings, start):
    deadline = start + settings.seconds
    if result.plan.route == "clarification":
        reason = result.plan.reason
        message = ("Please provide a transcript or text description." if reason == "text_required"
                   else "Which event, item or deadline are you asking about?")
        stop(result, reason, "clarification", message)
        return
    if result.plan.route == "calculator":
        tick = perf_counter()
        if tick >= deadline:
            stop(result, "deadline_exceeded")
            return
        trace = TraceStep(sequence=len(result.trace) + 1, component="calculator", reason=result.plan.reason,
                          status="completed", usage_source="local", cost_usd=0, elapsed_ms=0)
        result.trace.append(trace)
        try:
            trace.completion = calculate(question)
        except ValueError as exc:
            trace.status = "failed"
            trace.validation = "invalid_calculation"
            stop(result, "invalid_calculation", "clarification", str(exc))
            return
        finally:
            trace.elapsed_ms = (perf_counter() - tick) * 1000
            summarize(result)
        if perf_counter() >= deadline:
            stop(result, "deadline_exceeded")
            return
        trace.validation = "deterministic_result"
        result.answer = trace.completion
        result.signals.append(trace.validation)
        result.answer_confidence = "high"
        result.status = "answered"
        result.stop_reason = "answer_complete"
        return

    steps = result.plan.steps
    draft = feedback = ""
    candidate = None
    candidate_error = None
    usable = []
    scope_issue = None
    spent = 0.0
    format_retry_used = False
    while steps:
        verdict = None
        valid_verdict = False
        queue = deque(steps)
        retry = False
        while queue:
            operation = queue.popleft()
            remaining = deadline - perf_counter()
            if remaining <= 0:
                stop(result, "deadline_exceeded")
                return
            local = operation == "retrieve_top_3"
            tier = "strong" if operation in ("strong_answer", "strong_draft") else "small"
            model = None if local else provider.models[tier]
            if not local:
                if not provider.key:
                    stop(result, "provider_unavailable", "error", "Configure GROQ_API_KEY.")
                    return
                rate = settings.rates.get(model)
                if rate is None:
                    stop(result, "missing_model_price", "error", f"Configure MODEL_RATES_JSON for {model}.")
                    return
                prior = candidate.model_dump() if candidate else draft
                messages = messages_for(question, usable, operation, prior, feedback)
                response_format = output_format(messages, operation)
                if retry:
                    schema = response_format["json_schema"]["schema"]
                    messages[0]["content"] += " Return a JSON object matching this schema: " + json.dumps(schema)
                    response_format = {"type": "json_object"}
                reserve = reserve_charge(messages, rate, settings.max_output, response_format)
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
                    usable, scope_issue = scoped_passages(question, result.evidence)
                else:
                    result.totals.provider_calls += 1
                    options = {"json_object": True} if retry else {}
                    reply = provider.complete(messages, tier, operation, remaining, settings.max_output, **options)
                    retry = False
                    trace.completion = reply.text
                    trace.input_tokens, trace.output_tokens = reply.input_tokens, reply.output_tokens
                    if None not in (reply.input_tokens, reply.output_tokens):
                        trace.usage_source = "provider"
                        trace.cost_usd = rate.charge(reply.input_tokens, reply.output_tokens)
                    spent += reserve if trace.cost_usd is None else trace.cost_usd
                    if operation == "small_verify":
                        try:
                            verdict = Verdict.model_validate_json(reply.text)
                            valid_verdict = True
                        except ValidationError:
                            verdict = Verdict(supported=False, reason="Malformed verification response", evidence_ids=[])
                        result.verification.append(verdict)
                    elif operation in ("small_answer", "strong_answer"):
                        draft = reply.text
                    else:
                        candidate = None
                        candidate_error = None
                        draft = reply.text
                        try:
                            candidate = GroundedDraft.model_validate_json(reply.text)
                            draft = candidate.answer
                            if candidate.status == "insufficient_evidence":
                                candidate_error = "missing_answer"
                        except ValidationError:
                            candidate_error = "malformed_draft"
                        trace.validation = candidate_error
            except StructuredOutputError as exc:
                trace.status = "failed"
                trace.validation = "structured_output_rejected"
                spent += reserve
                if format_retry_used or not response_format:
                    stop(result, "execution_failed", "error", str(exc))
                    return
                format_retry_used = retry = True
                queue.appendleft(operation)
                result.signals.append("retry_structured_output")
                continue
            except RateLimitError as exc:
                trace.status = "failed"
                result.retry_after_seconds = exc.seconds
                stop(result, "rate_limited", "error", str(exc))
                return
            except TimeoutError as exc:
                trace.status = "failed"
                stop(result, "deadline_exceeded", message=str(exc) if isinstance(exc, ProviderTimeout)
                     else "The provider did not respond within the request deadline.")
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
            if local and result.mode == "adaptive" and not adequate(result.evidence, settings.evidence_threshold):
                stop(result, "insufficient_evidence", "clarification", "Please provide a relevant source passage.")
                return
            if local and result.mode == "adaptive" and scope_issue:
                stop(result, scope_issue, message="The retrieved sources do not support that fact for the named subject.")
                return

        band, reason, citations = confidence(draft, usable, bool(result.evidence), verdict,
                                            candidate.evidence_ids if candidate else [], question, settings.evidence_threshold)
        if candidate_error:
            band, reason, citations = "low", candidate_error, []
        if result.plan.route != "direct" and not adequate(usable, settings.evidence_threshold):
            band, reason = "low", "insufficient_evidence"
        result.signals.append(reason)
        result.trace[-1].validation = reason
        if (operation == "small_cited_answer" and candidate and candidate.status == "insufficient_evidence"
                and not candidate.evidence_ids and not candidate.answer.strip()):
            stop(result, "insufficient_evidence")
            return
        if (candidate and candidate.status == "insufficient_evidence" and not candidate.evidence_ids
                and valid_verdict and not verdict.supported and not verdict.evidence_ids):
            stop(result, "insufficient_evidence")
            return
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
        feedback = reason
        if verdict and not verdict.supported:
            feedback += f". Verifier: {verdict.reason}"
        if reason in ("unknown_citation_ids", "missing_citations", "malformed_draft"):
            submitted = candidate.evidence_ids if candidate else []
            feedback += f". Submitted {submitted}. Allowed IDs: {[p.section_id for p in result.evidence]}."
        result.escalations.append(f"{reason}: {' -> '.join(steps)}")
