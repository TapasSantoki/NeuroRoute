"""One editable handbook section per normalized FAISS vector."""
import hashlib
import json
import re
from copy import copy

from .ranking import bm25, fuse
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
        scope = next((line[2:].strip() for line in parts[0].splitlines() if line.startswith("# ")), None)
        for section in parts[1:]:
            heading, _, body = section.partition("\n")
            section_id, _, title = heading.partition(" ")
            if not title or not body.strip() or section_id in seen:
                raise ValueError(f"Empty or duplicate section in {path.name}: {heading}")
            seen.add(section_id)
            passages.append(Citation(document=path.name, source_scope=scope, section_id=section_id, title=title, text=body.strip()))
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
            self.version = str(saved["corpus_sha256"])
            self.index = faiss.deserialize_index(saved["index"])
            self.passages = [Citation(**row) for row in json.loads(str(saved["sections"]))]
        if path == INDEX and any(p.source_scope is None for p in self.passages):
            # Earlier handbook indexes predate document scope. Enrich only an
            # exact match to the on-disk sections and version the resulting view.
            current = read_sections(HANDBOOK)
            if [p.model_copy(update={"source_scope": None}) for p in current] == self.passages:
                self.passages = current
                sections = json.dumps([p.model_dump() for p in current], ensure_ascii=False)
                self.version = hashlib.sha256(sections.encode()).hexdigest()
        self.encoder = encoder

    def for_request(self, corpus, strategy, library, depth, constant):
        view = copy(self)
        view.library = library if corpus == "uploads" else None
        view.strategy = strategy
        view.depth = depth
        view.constant = constant
        view.diagnostics = {}
        return view

    def search(self, question):
        index, passages = self.index, self.passages
        version = self.version
        library = getattr(self, "library", None)
        if library is not None:
            passages, vectors, version = library.snapshot()
            if vectors:
                index = faiss.IndexFlatIP(vectors[0].shape[1])
                index.add(np.concatenate(vectors))

        strategy = getattr(self, "strategy", "dense")
        depth = getattr(self, "depth", 8)
        constant = getattr(self, "constant", 60)
        self.diagnostics = dict(strategy=strategy, corpus_version=version, candidate_depth=depth,
                                rrf_constant=constant, candidates=[])
        if not passages:
            return []
        vector = self.encoder.encode([question], normalize_embeddings=True)
        scores, ids = index.search(np.asarray(vector,dtype="float32"), len(passages))
        cosine = {int(i): float(s) for i,s in zip(ids[0], scores[0])}
        dense = list(cosine)[:depth]
        lexical = []
        keyword = {}
        if strategy == "hybrid":
            keyword = dict(enumerate(bm25(question, passages)))
            lexical = sorted((i for i in keyword if keyword[i] > 0), key=keyword.get, reverse=True)[:depth]
        fused = fuse(dense, lexical, constant) if strategy == "hybrid" else {}
        ranked = sorted(fused, key=fused.get, reverse=True) if fused else dense
        selected = []
        for rank,i in enumerate(ranked,1):
            p = passages[i]
            self.diagnostics["candidates"].append(dict(section_id=p.section_id, cosine=cosine[i],
                dense_rank=dense.index(i)+1 if i in dense else None, bm25=keyword.get(i),
                bm25_rank=lexical.index(i)+1 if i in lexical else None, rrf=fused.get(i), rank=rank))
            if rank <= 3:
                selected.append(p.model_copy(update=dict(similarity=cosine[i], corpus_version=version,
                    document_id=p.document_id or p.document)))
        return selected
