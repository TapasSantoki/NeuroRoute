"""Compare retrieval gates on the validation split only. Direct questions need no event evidence."""
import csv
from backend.app.retrieval import INDEX, Retriever, load_encoder
from scripts.train_classifier import DATA_PATH

if __name__ == "__main__":
    retriever = Retriever(INDEX, load_encoder(offline=True))
    with DATA_PATH.open(encoding="utf8") as source:
        rows = [r for r in csv.DictReader(source) if r["split"] == "validation"]
    scores = [(row["label"] != "direct", retriever.search(row["question"])[0].similarity)
              for row in rows]
    for cutoff in (.15, .20, .25, .30, .35, .40, .45, .50):
        hits = sum(needed == (score >= cutoff) for needed, score in scores)
        print(f"{cutoff:.2f}  {hits}/{len(rows)}")
