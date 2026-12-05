"""SQLite commits document metadata, normalized vectors and passages as one unit."""
import hashlib
import json
import sqlite3
from contextlib import closing

import numpy as np

from .ingestion import extract
from .retrieval import REVISION
from .schemas import Citation


class DocumentLibrary:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS documents (
                document_id TEXT PRIMARY KEY, filename TEXT, size_bytes INTEGER,
                chunk_count INTEGER, passages TEXT, vectors BLOB, encoder_revision TEXT)""")

    def list(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute("SELECT document_id,filename,size_bytes,chunk_count FROM documents ORDER BY document_id")
            return [dict(row, status="indexed") for row in rows]

    def add(self, filename, data, encoder):
        key, passages = extract(filename, data)
        vectors = np.asarray(encoder.encode([p.title + "\n" + p.text for p in passages],
                                            normalize_embeddings=True), dtype="float32")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            count = db.execute("SELECT COALESCE(SUM(chunk_count),0) FROM documents WHERE document_id!=?",(key,)).fetchone()[0]
            if count + len(passages) > 2000:
                raise ValueError("Upload corpus exceeds 2000 chunks.")
            db.execute("INSERT OR REPLACE INTO documents VALUES(?,?,?,?,?,?,?)",
                       (key,filename,len(data),len(passages),json.dumps([p.model_dump() for p in passages]),
                        vectors.tobytes(),REVISION))
        return dict(document_id=key, filename=filename, size_bytes=len(data),chunk_count=len(passages),status="indexed")

    def remove(self, key):
        with closing(sqlite3.connect(self.path)) as db, db:
            return db.execute("DELETE FROM documents WHERE document_id=?", (key,)).rowcount == 1

    def snapshot(self):
        passages, vectors, keys = [], [], []
        with closing(sqlite3.connect(self.path)) as db:
            for key, raw, blob, n, revision in db.execute(
                    "SELECT document_id,passages,vectors,chunk_count,encoder_revision FROM documents ORDER BY document_id"):
                if revision != REVISION:
                    raise ValueError("Reindex uploaded documents after encoder changes.")
                keys.append(key)
                passages.extend(Citation(**p) for p in json.loads(raw))
                vectors.append(np.frombuffer(blob,dtype="float32").reshape(n,-1))
        version = hashlib.sha256("".join(keys).encode()).hexdigest()
        return passages, vectors, version
