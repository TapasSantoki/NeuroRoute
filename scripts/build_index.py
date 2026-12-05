import argparse

from backend.app.retrieval import HANDBOOK, INDEX, build_index, load_encoder

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="Use the existing pinned local encoder")
    args = parser.parse_args()
    count = build_index(HANDBOOK, INDEX, load_encoder(offline=args.offline))
    print(f"Saved {count} indexed sections to {INDEX}")
