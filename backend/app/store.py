import json
import sqlite3
from contextlib import closing


class Store:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path)) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS requests (
                    id TEXT PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP, question TEXT,
                    mode TEXT, case_id TEXT, status TEXT, elapsed_ms REAL, cost_usd REAL, result TEXT
                );
                CREATE TABLE IF NOT EXISTS steps (
                    request_id TEXT REFERENCES requests(id), sequence INTEGER, component TEXT,
                    model TEXT, reason TEXT, status TEXT, elapsed_ms REAL, input_tokens INTEGER,
                    output_tokens INTEGER, usage_source TEXT, cost_usd REAL,
                    PRIMARY KEY(request_id, sequence)
                );
            """)

    def save(self, request, result):
        key = str(result.request_id)
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            db.execute("INSERT INTO requests(id,question,mode,case_id,status,elapsed_ms,cost_usd,result) "
                       "VALUES(?,?,?,?,?,?,?,?)", (key, request.question, result.mode, request.case_id,
                       result.status, result.totals.elapsed_ms, result.totals.cost_usd, result.model_dump_json()))
            db.executemany("INSERT INTO steps VALUES(?,?,?,?,?,?,?,?,?,?,?)", [
                (key, s.sequence, s.component, s.model, s.reason, s.status, s.elapsed_ms,
                 s.input_tokens, s.output_tokens, s.usage_source, s.cost_usd) for s in result.trace])

    def recent(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute(
                """SELECT id, created, question, mode, status, elapsed_ms, cost_usd,
                   json_extract(result, '$.plan.route') AS route,
                   json_extract(result, '$.totals.provider_calls') AS provider_calls,
                   json_extract(result, '$.answer_confidence') AS confidence,
                   json_array_length(result, '$.escalations') AS escalations
                   FROM requests ORDER BY rowid DESC LIMIT 50""")]

    def get(self, key):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT result FROM requests WHERE id=?", (str(key),)).fetchone()
            return json.loads(row[0]) if row else None
