from .schemas import Operation, Prediction, Route, RoutePlan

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
