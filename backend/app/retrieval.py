"""One editable handbook section per normalized FAISS vector."""
import hashlib
import json
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

import faiss
import numpy as np

from .classifier import ROOT
from .schemas import Citation

HANDBOOK = ROOT / "data/handbook"
INDEX = ROOT / "artifacts/handbook.npz"
ENCODER = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"


def read_sections(directory: Path) -> list[Citation]:
    passages = []
    seen = set()
    for path in sorted(directory.glob("*.md")):
        parts = re.split(r"^## ", path.read_text(encoding="utf-8"), flags=re.MULTILINE)
        for section in parts[1:]:
            heading, _, body = section.partition("\n")
            section_id, _, title = heading.partition(" ")
            if not title or not body.strip() or section_id in seen:
                raise ValueError(f"Empty or duplicate section in {path.name}: {heading}")
            seen.add(section_id)
            passages.append(Citation(document=path.name, section_id=section_id, title=title, text=body.strip()))
    if not passages:
        raise ValueError("No handbook sections found")
    return passages


def load_encoder(*, offline):
    from huggingface_hub import snapshot_download
    from sentence_transformers import SentenceTransformer

    directory = ROOT / "artifacts/models" / REVISION
    if not offline:
        snapshot_download(ENCODER, revision=REVISION, local_dir=directory,
                          allow_patterns=["*.json", "*.txt", "model.safetensors"],
                          ignore_patterns=["onnx/*", "openvino/*"])
    return SentenceTransformer(str(directory), device="cpu", local_files_only=True)


def build_index(directory, destination, encoder):
    passages = read_sections(directory)
    vectors = encoder.encode([p.title + "\n" + p.text for p in passages], normalize_embeddings=True)
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(np.asarray(vectors, dtype="float32"))
    sections = json.dumps([p.model_dump() for p in passages], ensure_ascii=False)
    destination.parent.mkdir(exist_ok=True, parents=True)
    with NamedTemporaryFile(dir=destination.parent, delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        with temp.open("wb") as stream:
            np.savez(stream, index=faiss.serialize_index(index), sections=sections,
                     corpus_sha256=hashlib.sha256(sections.encode()).hexdigest(),
                     encoder=ENCODER, revision=REVISION)
        temp.replace(destination)
    finally:
        temp.unlink(missing_ok=True)
    return len(passages)


class Retriever:
    def __init__(self, path, encoder):
        with np.load(path, allow_pickle=False) as saved:
            if str(saved["encoder"]) != ENCODER or str(saved["revision"]) != REVISION:
                raise ValueError("Encoder version changed. Rebuild the index.")
            self.index = faiss.deserialize_index(saved["index"])
            self.passages = [Citation(**row) for row in json.loads(str(saved["sections"]))]
        self.encoder = encoder

    def search(self, question):
        vector = self.encoder.encode([question], normalize_embeddings=True)
        scores, ids = self.index.search(np.asarray(vector, dtype="float32"), min(3, self.index.ntotal))
        return [self.passages[i].model_copy(update={"similarity": float(score)})
                for i, score in zip(ids[0], scores[0])]
