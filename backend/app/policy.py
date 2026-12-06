import re

from .calculator import requested
from .schemas import PlannerDecisions, Operation, Prediction, Route, RoutePlan

ROUTING_THRESHOLD = 0.65
PATHS: dict[Route, tuple[list[Operation], int]] = {
    "direct": (["small_answer"], 1),
    "lookup": (["retrieve_top_3", "small_cited_answer"], 1),
    "synthesis": (["retrieve_top_3", "strong_draft", "small_verify"], 2),
}


def select_plan(prediction: Prediction) -> RoutePlan:
    uncertain = prediction.probability < ROUTING_THRESHOLD
    route = "synthesis" if uncertain else prediction.label
    steps, budget = PATHS[route]
    return RoutePlan(route=route, steps=steps, model_call_budget=budget,
                     reason="uncertain_prediction" if uncertain else "predicted_class")


def baseline_plan():
    steps, budget = PATHS["synthesis"]
    return RoutePlan(route="synthesis", steps=steps, model_call_budget=budget, reason="fixed_baseline")

# Frozen from validation on 2026-12-05.
EVIDENCE_THRESHOLD = 0.30


def confidence(draft, evidence, grounded, verdict=None, evidence_ids=(), question="", threshold=EVIDENCE_THRESHOLD):
    text = draft.strip().lower()
    if not text or text == "insufficient_evidence" or (not grounded and re.match(
        r"^(?:i (?:cannot determine|don.t know|need more information)|could you clarify|"
        r"there is not enough information|insufficient_evidence)\b", text
    ) or not grounded and re.fullmatch(
        r"(?:which|what|who|when|where|can you|could you)\b[^.!?]*\?", text
    )):
        return "low", "missing_answer", []
    if not grounded:
        return "medium", "substantive_direct_answer", []
    ids = set(evidence_ids)
    cited = [p for p in evidence if p.section_id in ids]
    if not ids:
        return "low", "missing_citations", []
    normalized = re.sub("[\u2010-\u2014\u2212]", "-", draft)
    inline_ids = set(re.findall(r"[\[【]((?:[A-Z]+|D[0-9a-f]{16})-\d+)[\]】]", normalized))
    if len(cited) != len(ids) or not inline_ids <= ids:
        return "low", "unknown_citation_ids", []
    if not adequate(cited, threshold):
        return "low", "weak_cited_evidence", []
    if missing_named_subject(question, cited):
        return "low", "subject_absent", []
    years = set(re.findall(r"\b(?:19|20)\d{2}\b", draft))
    context = question + " " + " ".join(p.text for p in cited)
    if years.difference(re.findall(r"\b(?:19|20)\d{2}\b", context)):
        return "low", "unsupported_year", []
    if verdict is None:
        return "medium", "grounded_citations", cited
    if not verdict.supported or not verdict.evidence_ids or not set(verdict.evidence_ids) <= ids:
        return "low", "verification_failed", []
    return "high", "verified_evidence", cited


def adequate(evidence, threshold):
    return any(p.similarity is not None and p.similarity >= threshold for p in evidence)


def missing_named_subject(question, evidence):
    # Explicitly named events require an identifying source, even when the
    # requested attribute (e.g. registration) matches several documents.
    names = re.findall(
        r"\b((?:[A-Z][\w'-]*\s+){1,5}(?:Summit|Festival|Conference|Weekend|Workshop|Expo))\b",
        question,
    )
    names.extend(re.findall(
        r"\b((?:[A-Z][\w'-]* ){1,4}[A-Z][\w'-]*) (?=(?:event |company )?(?:registration|admission|tickets|fees|deadline)\b)",
        question,
    ))
    # A lower-case event name can still be identified by its grammatical role.
    names.extend(re.findall(
        r"\b(?:when (?:does|did|is)|deadline for) (?:the )?([\w'-]+(?: [\w'-]+){0,3} "
        r"(?:summit|festival|conference|weekend|workshop|expo)) (?=registration|admission|tickets)",
        question, re.I,
    ))
    context = " ".join(f"{p.source_scope or ''} {p.document} {p.title} {p.text}" for p in evidence)
    words = re.findall(r"[^\W_]+", context.casefold())
    searchable = " " + " ".join(words) + " "
    for name in names:
        name = re.sub(r"^(?:The|At|For|Does|Is|Can|When|Will)\s+", "", name)
        if " " not in name:
            continue
        if " " + " ".join(re.findall(r"[^\W_]+", name.casefold())) + " " not in searchable:
            return True
    return False


def next_steps(route, mode, escalated):
    if mode != "adaptive" or escalated:
        return []
    if route == "direct":
        return ["retrieve_top_3", "strong_draft"]
    return ["strong_draft", "small_verify"]


def budget_stop(calls, limit, available_usd, reserve, remaining_seconds):
    if remaining_seconds <= 0:
        return "deadline_exceeded"
    if calls >= limit:
        return "call_limit"
    if reserve > available_usd:
        return "cost_limit"
    return None

# Closed public-fact forms outside the event classifier's training distribution.
# Keep scoped, conditional and compound requests on the learned routing path.
def public_fact(question):
    if re.search(r"\b(?:event|handbook|document|uploaded|policy|according|if|and|our|my|this|that)\b", question, re.I):
        return False
    return bool(re.fullmatch(
        r"(?:what is (?:the )?(?:capital(?: city)?|chemical symbol|atomic number|SI unit) (?:of|for)|"
        r"name the (?:capital(?: city)?|author|inventor) of|who (?:wrote|painted|composed)|"
        r"define) [\w '-]+[.?!]?", question.strip(), re.I))


def plan_query(question, prediction, mode, settings, corpus="handbook"):
    plan = baseline_plan() if mode == "baseline" else select_plan(prediction)
    modality = "text"
    media = re.search(r"\b(?:attached|this|my|the uploaded)\s+(audio|recording|image|screenshot|photo(?![ -](?:ID|identification)\b))\b", question, re.I)
    if media:
        modality = "audio" if media[1].lower() in ("audio", "recording") else "image"
        plan = RoutePlan(route="clarification", steps=[], model_call_budget=0, reason="text_required")
    elif mode in ("always_small", "always_strong"):
        step = "small_answer" if mode == "always_small" else "strong_answer"
        plan = RoutePlan(route="direct", steps=[step], model_call_budget=1, reason="fixed_baseline")
    elif re.fullmatch(r"\s*(?:when|where|how much)\s+(?:is|was|will)\s+(?:it|that|this)(?:\s+(?:due|close|open|be))?\s*[?.!]*\s*", question, re.I):
        plan = RoutePlan(route="clarification", steps=[], model_call_budget=0, reason="missing_subject")
    elif mode == "adaptive" and requested(question):
        plan = RoutePlan(route="calculator", steps=["calculator"], model_call_budget=0, reason="arithmetic_requested")

    elif mode == "adaptive" and plan.route == "direct" and re.search(
        r"\b(?:according to|in|from) (?:my |our |the )?(?:uploaded )?(?:documents?|handbook|file|manual)\b",
        question, re.I
    ):
        plan = RoutePlan(route="lookup", steps=PATHS["lookup"][0], model_call_budget=1, reason="source_requested")
    elif mode == "adaptive" and corpus == "handbook" and plan.reason == "uncertain_prediction" and public_fact(question):
        plan = RoutePlan(route="direct", steps=["small_answer"], model_call_budget=1, reason="public_fact")

    local = plan.route in ("calculator", "clarification")
    complexity = {"direct": "low", "lookup": "moderate", "synthesis": "high"}[prediction.label]
    plan.decisions = PlannerDecisions(
        complexity="low" if plan.route == "calculator" else complexity,
        needs_retrieval="retrieve_top_3" in plan.steps, needs_tool=plan.route == "calculator",
        modality=modality, needs_verification="small_verify" in plan.steps,
        max_provider_calls=0 if local else settings.max_calls, max_cost_usd=0 if local else settings.max_usd,
        deadline_seconds=settings.seconds, max_output_tokens_per_call=0 if local else settings.max_output,
        reasons=[plan.reason, "classifier_" + prediction.label],
    )
    return plan
