"""Exercise the planning endpoint with the saved local model."""
from fastapi.testclient import TestClient

from backend.app.main import app

EXAMPLES = {
    "direct": "What does ID stand for?",
    "lookup": "What time does event registration close?",
    "synthesis": "Can a guest join our team if the mentor approves?",
}


if __name__ == "__main__":
    with TestClient(app) as client:
        for expected, question in EXAMPLES.items():
            response = client.post("/query", json={"question": question})
            response.raise_for_status()
            result = response.json()
            prediction, plan = result["prediction"], result["plan"]
            print(question)
            print(f"  {prediction['probabilities']}")
            print(f"  {plan['route']} ({plan['reason']}): {' -> '.join(plan['steps'])}")
            if plan["route"] != expected:
                raise SystemExit(f"Expected {expected}, received {plan['route']}")
