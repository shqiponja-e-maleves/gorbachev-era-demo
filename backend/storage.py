import json
import sqlite3
import uuid
import zlib
from datetime import datetime
from pathlib import Path

try:
    from .config import DB_PATH, ensure_local_dirs
except ImportError:
    from config import DB_PATH, ensure_local_dirs


def utc_now():
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"


class Storage:
    SESSION_TABLES = (
        "monthly_turns",
        "hard_state_snapshots",
        "state_deltas",
        "event_ledger",
        "document_ledger",
        "directive_ledger",
        "numeric_flows",
        "mechanism_invocation_ledger",
        "assumption_ledger",
        "external_param_consumption_ledger",
        "validation_runs",
        "model_call_ledger",
        "ui_projection",
        "game_sessions",
    )

    def __init__(self, db_path=None):
        ensure_local_dirs()
        self.db_path = str(db_path or DB_PATH)
        self.init_schema()

    def connect(self):
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 30000")
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def init_schema(self):
        schema = [
            """
            CREATE TABLE IF NOT EXISTS schema_metadata (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS script_versions (
                script_version TEXT PRIMARY KEY,
                script_hash TEXT NOT NULL,
                source_path TEXT NOT NULL,
                paragraph_count INTEGER NOT NULL,
                heading_count INTEGER NOT NULL,
                rule_count INTEGER NOT NULL,
                formula_count INTEGER NOT NULL,
                parsed_at TEXT NOT NULL,
                parse_summary TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS script_chunks (
                chunk_id TEXT PRIMARY KEY,
                script_version TEXT NOT NULL,
                paragraph_id TEXT NOT NULL,
                ordinal INTEGER NOT NULL,
                text TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS rule_catalog (
                row_id TEXT PRIMARY KEY,
                script_version TEXT NOT NULL,
                rule_id TEXT NOT NULL,
                paragraph_id TEXT NOT NULL,
                priority TEXT NOT NULL,
                text TEXT NOT NULL,
                keywords_json TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS formula_registry (
                row_id TEXT PRIMARY KEY,
                script_version TEXT NOT NULL,
                formula_id TEXT NOT NULL,
                formula_json TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS visibility_policy (
                script_version TEXT PRIMARY KEY,
                policy_json TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS game_sessions (
                session_id TEXT PRIMARY KEY,
                script_version TEXT NOT NULL,
                route_name TEXT NOT NULL,
                current_month_ordinal INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS game_saves (
                save_id TEXT PRIMARY KEY,
                save_name TEXT NOT NULL,
                saved_at TEXT NOT NULL,
                session_id TEXT NOT NULL,
                month_id TEXT NOT NULL,
                year_month TEXT NOT NULL,
                current_month_ordinal INTEGER NOT NULL,
                payload_json TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS save_blocks (
                save_id TEXT NOT NULL REFERENCES game_saves(save_id) ON DELETE CASCADE,
                block_no INTEGER NOT NULL,
                data BLOB NOT NULL,
                PRIMARY KEY (save_id, block_no)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS monthly_turns (
                turn_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                month_id TEXT NOT NULL,
                year_month TEXT NOT NULL,
                candidate_json TEXT NOT NULL,
                committed INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS hard_state_snapshots (
                snapshot_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                month_id TEXT NOT NULL,
                year_month TEXT NOT NULL,
                hard_state_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS state_deltas (
                delta_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                month_id TEXT NOT NULL,
                delta_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS event_ledger (
                event_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                month_id TEXT NOT NULL,
                event_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS document_ledger (
                document_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                month_id TEXT NOT NULL,
                document_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS directive_ledger (
                directive_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                month_id TEXT NOT NULL,
                directive_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS numeric_flows (
                flow_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                month_id TEXT NOT NULL,
                flow_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS mechanism_invocation_ledger (
                invocation_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                month_id TEXT NOT NULL,
                invocation_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS assumption_ledger (
                ledger_id TEXT PRIMARY KEY,
                timeline_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                month_id TEXT NOT NULL,
                assumptions_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS external_param_consumption_ledger (
                invocation_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                month_id TEXT NOT NULL,
                invocation_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS validation_runs (
                validation_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                month_id TEXT NOT NULL,
                report_json TEXT NOT NULL,
                frontend_commit_allowed INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS model_call_ledger (
                call_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                month_id TEXT NOT NULL,
                phase TEXT NOT NULL,
                provider TEXT NOT NULL,
                model_label TEXT NOT NULL,
                model_id TEXT NOT NULL,
                source TEXT NOT NULL,
                status TEXT NOT NULL,
                call_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS ui_projection (
                projection_id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                month_id TEXT NOT NULL,
                year_month TEXT NOT NULL,
                projection_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS regression_runs (
                run_id TEXT PRIMARY KEY,
                run_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS audit_logs (
                audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                month_id TEXT,
                action TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS structured_rule_table (
                rule_id TEXT PRIMARY KEY,
                script_version TEXT NOT NULL,
                module TEXT NOT NULL,
                priority TEXT NOT NULL,
                visibility_level TEXT NOT NULL,
                failure_code TEXT NOT NULL,
                rule_json TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS layer_contracts (
                script_version TEXT PRIMARY KEY,
                contracts_json TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS parameter_registry (
                script_version TEXT PRIMARY KEY,
                parameters_json TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS regression_samples (
                sample_id TEXT PRIMARY KEY,
                script_version TEXT NOT NULL,
                month_id TEXT NOT NULL,
                sample_json TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS module_references (
                row_id TEXT PRIMARY KEY,
                script_version TEXT NOT NULL,
                module TEXT NOT NULL,
                reference_json TEXT NOT NULL
            )
            """,
        ]
        with self.connect() as conn:
            for stmt in schema:
                conn.execute(stmt)
            self.ensure_optional_columns(conn)
            self.ensure_indexes(conn)
            conn.execute(
                """
                INSERT OR REPLACE INTO schema_metadata (key, value, updated_at)
                VALUES (?, ?, ?)
                """,
                ("schema_version", "2026-06-13-runtime-hardening-v1", utc_now()),
            )
            conn.commit()

    def ensure_optional_columns(self, conn):
        optional = {
            "hard_state_snapshots": {
                "timeline_id": "TEXT NOT NULL DEFAULT 'main'",
                "branch_id": "TEXT NOT NULL DEFAULT 'main'",
                "parent_timeline_id": "TEXT",
                "fork_month": "TEXT",
                "snapshot_digest": "TEXT",
            },
            "regression_runs": {
                "session_id": "TEXT NOT NULL DEFAULT ''",
            },
        }
        for table, columns in optional.items():
            existing = {row["name"] for row in conn.execute("PRAGMA table_info(%s)" % table).fetchall()}
            for name, decl in columns.items():
                if name not in existing:
                    conn.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, name, decl))

    def ensure_indexes(self, conn):
        indexes = [
            "CREATE INDEX IF NOT EXISTS idx_monthly_turns_session_month ON monthly_turns(session_id, month_id)",
            "CREATE INDEX IF NOT EXISTS idx_monthly_turns_session_created ON monthly_turns(session_id, created_at)",
            "CREATE INDEX IF NOT EXISTS idx_hard_state_session_month ON hard_state_snapshots(session_id, month_id)",
            "CREATE INDEX IF NOT EXISTS idx_state_deltas_session_month ON state_deltas(session_id, month_id)",
            "CREATE INDEX IF NOT EXISTS idx_event_ledger_session_month ON event_ledger(session_id, month_id)",
            "CREATE INDEX IF NOT EXISTS idx_document_ledger_session_month ON document_ledger(session_id, month_id)",
            "CREATE INDEX IF NOT EXISTS idx_directive_ledger_session_month ON directive_ledger(session_id, month_id)",
            "CREATE INDEX IF NOT EXISTS idx_numeric_flows_session_month ON numeric_flows(session_id, month_id)",
            "CREATE INDEX IF NOT EXISTS idx_mechanism_invocation_session_month ON mechanism_invocation_ledger(session_id, month_id)",
            "CREATE INDEX IF NOT EXISTS idx_assumption_ledger_session_month ON assumption_ledger(session_id, month_id)",
            "CREATE INDEX IF NOT EXISTS idx_external_param_session_month ON external_param_consumption_ledger(session_id, month_id)",
            "CREATE INDEX IF NOT EXISTS idx_validation_runs_session_month ON validation_runs(session_id, month_id)",
            "CREATE INDEX IF NOT EXISTS idx_model_call_session_month ON model_call_ledger(session_id, month_id)",
            "CREATE INDEX IF NOT EXISTS idx_ui_projection_session_month ON ui_projection(session_id, month_id)",
            "CREATE INDEX IF NOT EXISTS idx_audit_logs_session_action ON audit_logs(session_id, action)",
            "CREATE INDEX IF NOT EXISTS idx_regression_runs_session ON regression_runs(session_id)",
        ]
        for stmt in indexes:
            conn.execute(stmt)

    def save_script_index(self, script_index, source_path):
        summary = script_index.to_jsonable()
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO script_versions
                (script_version, script_hash, source_path, paragraph_count, heading_count, rule_count, formula_count, parsed_at, parse_summary)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    script_index.script_version,
                    script_index.script_hash,
                    str(source_path),
                    len(script_index.paragraphs),
                    len(script_index.heading_index),
                    len(script_index.rule_catalog),
                    len(script_index.formula_registry),
                    now,
                    json.dumps(summary, ensure_ascii=False),
                ),
            )
            for para in script_index.paragraph_index:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO script_chunks
                    (chunk_id, script_version, paragraph_id, ordinal, text)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        "%s:%s" % (script_index.script_version, para["paragraph_id"]),
                        script_index.script_version,
                        para["paragraph_id"],
                        para["ordinal"],
                        para["text"],
                    ),
                )
            for rule in script_index.rule_catalog:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO rule_catalog
                    (row_id, script_version, rule_id, paragraph_id, priority, text, keywords_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "%s:%s" % (script_index.script_version, rule["rule_id"]),
                        script_index.script_version,
                        rule["rule_id"],
                        rule["paragraph_id"],
                        rule["priority"],
                        rule["text"],
                        json.dumps(rule.get("keywords", []), ensure_ascii=False),
                    ),
                )
            for formula in script_index.formula_registry:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO formula_registry
                    (row_id, script_version, formula_id, formula_json)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        "%s:%s" % (script_index.script_version, formula["formula_id"]),
                        script_index.script_version,
                        formula["formula_id"],
                        json.dumps(formula, ensure_ascii=False),
                    ),
                )
            conn.execute(
                """
                INSERT OR REPLACE INTO visibility_policy (script_version, policy_json)
                VALUES (?, ?)
                """,
                (script_index.script_version, json.dumps(script_index.visibility_policy, ensure_ascii=False)),
            )
            self.save_structured_resources(conn, script_index)
            conn.commit()

    def save_structured_resources(self, conn, script_index):
        resources = getattr(script_index, "structured_resources", {}) or {}
        for rule in resources.get("rule_table") or []:
            conn.execute(
                """
                INSERT OR REPLACE INTO structured_rule_table
                (rule_id, script_version, module, priority, visibility_level, failure_code, rule_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rule["rule_id"],
                    script_index.script_version,
                    rule.get("module", ""),
                    rule.get("priority", ""),
                    rule.get("visibility_level", ""),
                    rule.get("failure_code", ""),
                    json.dumps(rule, ensure_ascii=False),
                ),
            )
        if resources.get("layer_contracts"):
            conn.execute(
                "INSERT OR REPLACE INTO layer_contracts (script_version, contracts_json) VALUES (?, ?)",
                (script_index.script_version, json.dumps(resources["layer_contracts"], ensure_ascii=False)),
            )
        if resources.get("parameter_registry"):
            conn.execute(
                "INSERT OR REPLACE INTO parameter_registry (script_version, parameters_json) VALUES (?, ?)",
                (script_index.script_version, json.dumps(resources["parameter_registry"], ensure_ascii=False)),
            )
        for sample in resources.get("regression_samples") or []:
            conn.execute(
                """
                INSERT OR REPLACE INTO regression_samples
                (sample_id, script_version, month_id, sample_json)
                VALUES (?, ?, ?, ?)
                """,
                (
                    sample["regression_sample_id"],
                    script_index.script_version,
                    sample.get("month_id", ""),
                    json.dumps(sample, ensure_ascii=False),
                ),
            )
        for ref in resources.get("module_references") or []:
            conn.execute(
                """
                INSERT OR REPLACE INTO module_references
                (row_id, script_version, module, reference_json)
                VALUES (?, ?, ?, ?)
                """,
                (
                    "%s:%s" % (script_index.script_version, ref.get("module", "")),
                    script_index.script_version,
                    ref.get("module", ""),
                    json.dumps(ref, ensure_ascii=False),
                ),
            )

    def create_session(self, session_id, script_version, route_name):
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO game_sessions
                (session_id, script_version, route_name, current_month_ordinal, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (session_id, script_version, route_name, 0, now, now),
            )
            conn.commit()

    def get_session(self, session_id):
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM game_sessions WHERE session_id = ?", (session_id,)).fetchone()
        return dict(row) if row else None

    def create_save(self, session_id, save_name):
        session = self.get_session(session_id)
        if not session:
            raise ValueError("unknown session_id")
        latest = self.latest_projection(session_id)
        if not latest or not (latest["projection"].get("timeline") or {}).get("committed"):
            raise ValueError("本月尚未完成入档，请等待月报生成后再保存。")
        month_id = latest["month_id"]
        year_month = latest["year_month"]
        save_id = "SAVE-%s-%s" % (datetime.utcnow().strftime("%Y%m%d%H%M%S"), uuid.uuid4().hex[:8])
        saved_at = utc_now()
        clean_name = (save_name or "").strip()[:80] or "未命名存档"
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO game_saves
                (save_id, save_name, saved_at, session_id, month_id, year_month, current_month_ordinal, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    save_id,
                    clean_name,
                    saved_at,
                    session_id,
                    month_id,
                    year_month,
                    int(session.get("current_month_ordinal") or 0),
                    "{}",
                ),
            )
            blocks = self._write_save_blocks(conn, save_id, session_id)
            conn.execute("UPDATE game_saves SET payload_json = ? WHERE save_id = ?",
                         (json.dumps({"format": "rows-v1", "blocks": blocks}), save_id))
            conn.commit()
        return {
            "save_id": save_id,
            "save_name": clean_name,
            "saved_at": saved_at,
            "session_id": session_id,
            "month_id": month_id,
            "year_month": year_month,
            "current_month_ordinal": int(session.get("current_month_ordinal") or 0),
        }

    def _write_save_blocks(self, conn, save_id, session_id):
        # Keep each turn bounded in memory and avoid SQLite's single-value limit.
        block = bytearray()
        number = 0

        def flush():
            nonlocal number
            conn.execute("INSERT INTO save_blocks VALUES (?, ?, ?)",
                         (save_id, number, zlib.compress(block, 1)))
            number += 1
            block.clear()

        for table in self.SESSION_TABLES:
            cursor = conn.execute("SELECT * FROM %s WHERE session_id = ? ORDER BY rowid" % table, (session_id,))
            for row in cursor:
                block.extend(json.dumps([table, dict(row)], ensure_ascii=False).encode("utf8"))
                block.append(10)
                if len(block) >= 2 * 1024 * 1024:
                    flush()
        if block:
            flush()
        return number

    def _restore_blocks(self, save):
        session_id = save["session_id"]
        with self.connect() as conn:
            self._clear_session(conn, session_id)
            inserts = {}
            for table in self.SESSION_TABLES:
                columns = [row["name"] for row in conn.execute("PRAGMA table_info(%s)" % table)]
                values = ", ".join(":" + column for column in columns)
                inserts[table] = "INSERT INTO %s (%s) VALUES (%s)" % (table, ", ".join(columns), values)
            count = 0
            cursor = conn.execute("SELECT block_no, data FROM save_blocks WHERE save_id = ? ORDER BY block_no",
                                  (save["save_id"],))
            for block in cursor:
                if block["block_no"] != count:
                    raise ValueError("存档数据不连续")
                for line in zlib.decompress(block["data"]).split(b"\n"):
                    if not line:
                        continue
                    item = json.loads(line)
                    if not isinstance(item, list) or len(item) != 2 or not isinstance(item[0], str) or not isinstance(item[1], dict):
                        raise ValueError("存档数据不完整")
                    table, row = item
                    if row.get("session_id") != session_id or table not in inserts:
                        raise ValueError("存档会话不匹配")
                    conn.execute(inserts[table], row)
                count += 1
            if not count or count != save["payload"]["blocks"]:
                raise ValueError("存档数据不完整")
            self._validate_restored_session(conn, session_id, save["current_month_ordinal"])

    def _validate_restored_session(self, conn, session_id, ordinal):
        row = conn.execute("SELECT current_month_ordinal FROM game_sessions WHERE session_id = ?", (session_id,)).fetchone()
        if not row or row[0] != ordinal:
            raise ValueError("存档月份不匹配")
        if ordinal:
            for table in ("ui_projection", "hard_state_snapshots"):
                if not conn.execute("SELECT 1 FROM %s WHERE session_id = ? AND month_id = ?" % table,
                                    (session_id, "M%02d" % ordinal)).fetchone():
                    raise ValueError("存档缺少本月材料")

    def list_saves(self):
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT save_id, save_name, saved_at, session_id, month_id, year_month, current_month_ordinal
                FROM game_saves
                ORDER BY saved_at DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def get_save(self, save_id):
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM game_saves WHERE save_id = ?", (save_id,)).fetchone()
        if not row:
            return None
        data = dict(row)
        try:
            payload = json.loads(data.pop("payload_json"))
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise ValueError("存档数据不完整") from error
        if not isinstance(payload, dict) or (payload.get("format") == "rows-v1" and type(payload.get("blocks")) is not int):
            raise ValueError("存档数据不完整")
        data["payload"] = payload
        return data

    def save_session_id(self, save_id):
        with self.connect() as conn:
            row = conn.execute("SELECT session_id FROM game_saves WHERE save_id = ?", (save_id,)).fetchone()
        if not row:
            raise ValueError("unknown save_id")
        return row["session_id"]

    def delete_save(self, save_id):
        with self.connect() as conn:
            save = conn.execute("SELECT save_name FROM game_saves WHERE save_id = ?", (save_id,)).fetchone()
        if not save:
            return {"deleted": False, "save_id": save_id}
        with self.connect() as conn:
            conn.execute("DELETE FROM game_saves WHERE save_id = ?", (save_id,))
            conn.commit()
        return {"deleted": True, "save_id": save_id, "save_name": save["save_name"]}

    def restore_save(self, save_id):
        save = self.get_save(save_id)
        if not save:
            raise ValueError("unknown save_id")
        payload = save["payload"]
        if payload.get("format") == "rows-v1":
            try:
                self._restore_blocks(save)
            except (zlib.error, json.JSONDecodeError, UnicodeDecodeError, sqlite3.IntegrityError, sqlite3.ProgrammingError) as error:
                raise ValueError("存档数据不完整") from error
        else:
            sessions = payload.get("game_sessions") or []
            if len(sessions) != 1 or sessions[0].get("session_id") != save["session_id"]:
                raise ValueError("存档会话不匹配")
            self.restore_game_data(payload, replace_session=save["session_id"])
        projection = self.latest_projection(save["session_id"])
        return {
            "save_id": save_id,
            "save_name": save.get("save_name"),
            "session_id": save["session_id"],
            "projection": projection["projection"] if projection else None,
        }

    def update_session_month(self, session_id, ordinal):
        with self.connect() as conn:
            self._update_session_month_conn(conn, session_id, ordinal)
            conn.commit()

    def _update_session_month_conn(self, conn, session_id, ordinal):
        conn.execute(
            "UPDATE game_sessions SET current_month_ordinal = ?, updated_at = ? WHERE session_id = ?",
            (ordinal, utc_now(), session_id),
        )

    def insert_json(self, table, key_field, key_value, payload, extra=None):
        extra = extra or {}
        with self.connect() as conn:
            self._insert_json_conn(conn, table, key_value, payload, extra, utc_now())
            conn.commit()

    def _insert_json_conn(self, conn, table, key_value, payload, extra, now):
        if table == "monthly_turns":
            conn.execute(
                """
                INSERT OR REPLACE INTO monthly_turns
                (turn_id, session_id, month_id, year_month, candidate_json, committed, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    key_value,
                    extra["session_id"],
                    extra["month_id"],
                    extra["year_month"],
                    json.dumps(payload, ensure_ascii=False),
                    int(extra.get("committed", 0)),
                    now,
                ),
            )
        elif table == "hard_state_snapshots":
            conn.execute(
                """
                INSERT OR REPLACE INTO hard_state_snapshots
                (snapshot_id, session_id, month_id, year_month, hard_state_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (key_value, extra["session_id"], extra["month_id"], extra["year_month"], json.dumps(payload, ensure_ascii=False), now),
            )
        elif table == "state_deltas":
            conn.execute(
                "INSERT OR REPLACE INTO state_deltas (delta_id, session_id, month_id, delta_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (key_value, extra["session_id"], extra["month_id"], json.dumps(payload, ensure_ascii=False), now),
            )
        elif table == "validation_runs":
            conn.execute(
                """
                INSERT OR REPLACE INTO validation_runs
                (validation_id, session_id, month_id, report_json, frontend_commit_allowed, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    key_value,
                    extra["session_id"],
                    extra["month_id"],
                    json.dumps(payload, ensure_ascii=False),
                    int(extra.get("frontend_commit_allowed", 0)),
                    now,
                ),
            )
        elif table == "ui_projection":
            conn.execute(
                """
                INSERT OR REPLACE INTO ui_projection
                (projection_id, session_id, month_id, year_month, projection_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (key_value, extra["session_id"], extra["month_id"], extra["year_month"], json.dumps(payload, ensure_ascii=False), now),
            )
        else:
            raise ValueError("unsupported table: %s" % table)

    def insert_ledger_items(self, table, id_field, session_id, month_id, items):
        with self.connect() as conn:
            self._insert_ledger_items_conn(conn, table, id_field, session_id, month_id, items, utc_now())
            conn.commit()

    def _insert_ledger_items_conn(self, conn, table, id_field, session_id, month_id, items, now):
        table_map = {
            "event_ledger": ("event_id", "event_json"),
            "document_ledger": ("document_id", "document_json"),
            "directive_ledger": ("directive_id", "directive_json"),
            "numeric_flows": ("flow_id", "flow_json"),
            "mechanism_invocation_ledger": ("invocation_id", "invocation_json"),
            "external_param_consumption_ledger": ("invocation_id", "invocation_json"),
        }
        key_col, json_col = table_map[table]
        if table == "numeric_flows":
            items = [item for item in items if isinstance(item, dict) and item.get(id_field)]
        for item in items:
            if not isinstance(item, dict) or not item.get(id_field):
                continue
            item_id = item[id_field]
            storage_id = "%s:%s" % (session_id, item_id)
            conn.execute(
                "INSERT OR REPLACE INTO %s (%s, session_id, month_id, %s, created_at) VALUES (?, ?, ?, ?, ?)" % (table, key_col, json_col),
                (storage_id, session_id, month_id, json.dumps(item, ensure_ascii=False), now),
            )

    def insert_assumption_ledger(self, ledger_id, timeline_id, session_id, month_id, assumptions):
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO assumption_ledger
                (ledger_id, timeline_id, session_id, month_id, assumptions_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    ledger_id,
                    timeline_id or "main",
                    session_id,
                    month_id,
                    json.dumps(assumptions or {}, ensure_ascii=False),
                    now,
                ),
            )
            conn.commit()

    def insert_external_param_consumption(self, session_id, month_id, record):
        if not isinstance(record, dict) or not record.get("invocation_id"):
            raise ValueError("external parameter consumption record must include invocation_id")
        self.insert_ledger_items(
            "external_param_consumption_ledger",
            "invocation_id",
            session_id,
            month_id,
            [record],
        )

    def latest_projection(self, session_id):
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT ui.* FROM ui_projection AS ui
                JOIN game_sessions AS session ON session.session_id = ui.session_id
                WHERE ui.session_id = ?
                  AND ui.month_id = printf('M%02d', session.current_month_ordinal)
                ORDER BY ui.created_at DESC
                LIMIT 1
                """,
                (session_id,),
            ).fetchone()
        if not row:
            return None
        data = dict(row)
        data["projection"] = json.loads(data.pop("projection_json"))
        return data

    def list_turns(self, session_id):
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT month_id, year_month, committed, created_at
                FROM monthly_turns
                WHERE session_id = ?
                ORDER BY created_at ASC
                """,
                (session_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def latest_hard_state(self, session_id):
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM hard_state_snapshots
                WHERE session_id = ?
                ORDER BY CAST(SUBSTR(month_id, 2) AS INTEGER) DESC, created_at DESC
                LIMIT 1
                """,
                (session_id,),
            ).fetchone()
        if not row:
            return None
        data = dict(row)
        return json.loads(data["hard_state_json"])

    def export_game_data(self, session_id=None):
        with self.connect() as conn:
            return {
                "game_sessions": self.export_table(conn, "game_sessions", session_id, None),
                "monthly_turns": self.export_table(conn, "monthly_turns", session_id, {"candidate_json": "candidate"}),
                "hard_state_snapshots": self.export_table(conn, "hard_state_snapshots", session_id, {"hard_state_json": "hard_state"}),
                "state_deltas": self.export_table(conn, "state_deltas", session_id, {"delta_json": "delta"}),
                "event_ledger": self.export_table(conn, "event_ledger", session_id, {"event_json": "event"}),
                "document_ledger": self.export_table(conn, "document_ledger", session_id, {"document_json": "document"}),
                "directive_ledger": self.export_table(conn, "directive_ledger", session_id, {"directive_json": "directive"}),
                "numeric_flows": self.export_table(conn, "numeric_flows", session_id, {"flow_json": "flow"}),
                "mechanism_invocation_ledger": self.export_table(conn, "mechanism_invocation_ledger", session_id, {"invocation_json": "invocation"}),
                "assumption_ledger": self.export_table(conn, "assumption_ledger", session_id, {"assumptions_json": "assumptions"}),
                "external_param_consumption_ledger": self.export_table(conn, "external_param_consumption_ledger", session_id, {"invocation_json": "invocation"}),
                "validation_runs": self.export_table(conn, "validation_runs", session_id, {"report_json": "report"}),
                "model_call_ledger": self.export_table(conn, "model_call_ledger", session_id, {"call_json": "call"}),
                "ui_projection": self.export_table(conn, "ui_projection", session_id, {"projection_json": "projection"}),
                "audit_logs": self.export_table(conn, "audit_logs", session_id, {"payload_json": "payload"}),
                "regression_runs": self.export_regression_runs(conn, session_id),
            }

    def export_table(self, conn, table, session_id, json_columns):
        if session_id:
            rows = conn.execute("SELECT * FROM %s WHERE session_id = ? ORDER BY created_at ASC" % table, (session_id,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM %s ORDER BY created_at ASC" % table).fetchall()
        return [self.export_row(row, json_columns) for row in rows]

    def export_regression_runs(self, conn, session_id):
        if session_id:
            rows = conn.execute(
                "SELECT * FROM regression_runs WHERE session_id = ? ORDER BY created_at ASC",
                (session_id,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM regression_runs ORDER BY created_at ASC").fetchall()
        return [self.export_row(row, {"run_json": "run"}) for row in rows]

    def export_row(self, row, json_columns):
        item = dict(row)
        for source_key, target_key in (json_columns or {}).items():
            if source_key in item:
                raw = item.pop(source_key)
                try:
                    item[target_key] = json.loads(raw)
                except Exception:
                    item[target_key] = raw
        return item

    def restore_game_data(self, payload, replace_session=None):
        with self.connect() as conn:
            if replace_session:
                self._clear_session(conn, replace_session)
                ordinal = int(payload["game_sessions"][0]["current_month_ordinal"])
                for table in self.SESSION_TABLES:
                    rows = payload.get(table) or []
                    if any(row.get("session_id") != replace_session for row in rows):
                        raise ValueError("存档会话不匹配")
                    if table != "game_sessions":
                        payload[table] = [r for r in rows if not r.get("month_id") or
                                          not r["month_id"].startswith("M") or
                                          not r["month_id"][1:].isdigit() or int(r["month_id"][1:]) <= ordinal]
            for row in payload.get("game_sessions") or []:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO game_sessions
                    (session_id, script_version, route_name, current_month_ordinal, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row.get("session_id"),
                        row.get("script_version"),
                        row.get("route_name"),
                        int(row.get("current_month_ordinal") or 0),
                        row.get("created_at") or utc_now(),
                        row.get("updated_at") or utc_now(),
                    ),
                )
            for row in payload.get("monthly_turns") or []:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO monthly_turns
                    (turn_id, session_id, month_id, year_month, candidate_json, committed, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row.get("turn_id"),
                        row.get("session_id"),
                        row.get("month_id"),
                        row.get("year_month"),
                        json.dumps(row.get("candidate") or {}, ensure_ascii=False),
                        int(row.get("committed") or 0),
                        row.get("created_at") or utc_now(),
                    ),
                )
            for row in payload.get("hard_state_snapshots") or []:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO hard_state_snapshots
                    (snapshot_id, session_id, month_id, year_month, hard_state_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row.get("snapshot_id"),
                        row.get("session_id"),
                        row.get("month_id"),
                        row.get("year_month"),
                        json.dumps(row.get("hard_state") or {}, ensure_ascii=False),
                        row.get("created_at") or utc_now(),
                    ),
                )
            for row in payload.get("state_deltas") or []:
                conn.execute(
                    "INSERT OR REPLACE INTO state_deltas (delta_id, session_id, month_id, delta_json, created_at) VALUES (?, ?, ?, ?, ?)",
                    (
                        row.get("delta_id"),
                        row.get("session_id"),
                        row.get("month_id"),
                        json.dumps(row.get("delta") or {}, ensure_ascii=False),
                        row.get("created_at") or utc_now(),
                    ),
                )
            ledger_specs = [
                ("event_ledger", "event_id", "event"),
                ("document_ledger", "document_id", "document"),
                ("directive_ledger", "directive_id", "directive"),
                ("numeric_flows", "flow_id", "flow"),
                ("mechanism_invocation_ledger", "invocation_id", "invocation"),
                ("external_param_consumption_ledger", "invocation_id", "invocation"),
            ]
            for table, id_col, json_key in ledger_specs:
                json_col = table.replace("_ledger", "_json")
                if table == "numeric_flows":
                    json_col = "flow_json"
                if table in ("mechanism_invocation_ledger", "external_param_consumption_ledger"):
                    json_col = "invocation_json"
                for row in payload.get(table) or []:
                    conn.execute(
                        "INSERT OR REPLACE INTO %s (%s, session_id, month_id, %s, created_at) VALUES (?, ?, ?, ?, ?)" % (table, id_col, json_col),
                        (
                            row.get(id_col),
                            row.get("session_id"),
                            row.get("month_id"),
                            json.dumps(row.get(json_key) or {}, ensure_ascii=False),
                            row.get("created_at") or utc_now(),
                        ),
                    )
            for row in payload.get("assumption_ledger") or []:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO assumption_ledger
                    (ledger_id, timeline_id, session_id, month_id, assumptions_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row.get("ledger_id"),
                        row.get("timeline_id") or "main",
                        row.get("session_id"),
                        row.get("month_id"),
                        json.dumps(row.get("assumptions") or {}, ensure_ascii=False),
                        row.get("created_at") or utc_now(),
                    ),
                )
            for row in payload.get("validation_runs") or []:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO validation_runs
                    (validation_id, session_id, month_id, report_json, frontend_commit_allowed, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row.get("validation_id"),
                        row.get("session_id"),
                        row.get("month_id"),
                        json.dumps(row.get("report") or {}, ensure_ascii=False),
                        int(row.get("frontend_commit_allowed") or 0),
                        row.get("created_at") or utc_now(),
                    ),
                )
            for row in payload.get("model_call_ledger") or []:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO model_call_ledger
                    (call_id, session_id, month_id, phase, provider, model_label, model_id, source, status, call_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row.get("call_id"),
                        row.get("session_id"),
                        row.get("month_id"),
                        row.get("phase", ""),
                        row.get("provider", ""),
                        row.get("model_label", ""),
                        row.get("model_id", ""),
                        row.get("source", ""),
                        row.get("status", ""),
                        json.dumps(row.get("call") or {}, ensure_ascii=False),
                        row.get("created_at") or utc_now(),
                    ),
                )
            for row in payload.get("ui_projection") or []:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO ui_projection
                    (projection_id, session_id, month_id, year_month, projection_json, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row.get("projection_id"),
                        row.get("session_id"),
                        row.get("month_id"),
                        row.get("year_month"),
                        json.dumps(row.get("projection") or {}, ensure_ascii=False),
                        row.get("created_at") or utc_now(),
                    ),
                )
            if replace_session:
                self._validate_restored_session(conn, replace_session, ordinal)
            conn.commit()

    def _clear_session(self, conn, session_id):
        for table in self.SESSION_TABLES:
            conn.execute("DELETE FROM %s WHERE session_id = ?" % table, (session_id,))

    def count_records(self, session_id=None):
        with self.connect() as conn:
            suffix = " WHERE session_id = ?" if session_id else ""
            params = (session_id,) if session_id else ()
            return sum(conn.execute("SELECT COUNT(*) FROM " + table + suffix, params).fetchone()[0]
                       for table in self.SESSION_TABLES + ("audit_logs", "regression_runs"))

    def summary_data(self, session_id):
        with self.connect() as conn:
            conn.execute("BEGIN")
            result = {"monthly_turns": [dict(row) for row in conn.execute(
                "SELECT month_id, year_month, committed FROM monthly_turns WHERE session_id = ? ORDER BY rowid",
                (session_id,))]}
            for table, column, key in (("ui_projection", "projection_json", "projection"),
                                       ("hard_state_snapshots", "hard_state_json", "hard_state"),
                                       ("state_deltas", "delta_json", "delta")):
                row = conn.execute(
                    "SELECT %s FROM %s WHERE session_id = ? AND month_id = "
                    "(SELECT printf('M%%02d', current_month_ordinal) FROM game_sessions WHERE session_id = ?)"
                    % (column, table), (session_id, session_id)).fetchone()
                result[table] = [{key: json.loads(row[0])}] if row else []
            for table, column, key in (("document_ledger", "document_json", "document"),
                                       ("directive_ledger", "directive_json", "directive"),
                                       ("numeric_flows", "flow_json", "flow")):
                result[table] = self.export_table(conn, table, session_id, {column: key})
            return result

    def reset_game_data(self, session_id=None):
        with self.connect() as conn:
            if session_id:
                self._clear_session(conn, session_id)
                conn.execute("DELETE FROM audit_logs WHERE session_id = ?", (session_id,))
                conn.execute("DELETE FROM regression_runs WHERE session_id = ?", (session_id,))
                conn.execute(
                    "INSERT INTO audit_logs (session_id, month_id, action, payload_json, created_at) VALUES (?, ?, ?, ?, ?)",
                    (None, None, "GAME-RESET", json.dumps({"scope": "session", "cleared_session_id": session_id}, ensure_ascii=False), utc_now()),
                )
            else:
                for table in self.SESSION_TABLES:
                    conn.execute("DELETE FROM %s" % table)
                conn.execute("DELETE FROM regression_runs")
                conn.execute("DELETE FROM audit_logs")
                conn.execute(
                    "INSERT INTO audit_logs (session_id, month_id, action, payload_json, created_at) VALUES (?, ?, ?, ?, ?)",
                    (None, None, "GAME-RESET", json.dumps({"scope": "all_sessions"}, ensure_ascii=False), utc_now()),
                )
            conn.commit()

    def rebuild_runtime_database(self, script_index=None, source_path=None, audit_action=None, audit_payload=None):
        deleted_files = self.delete_database_files()
        self.init_schema()
        if script_index is not None and source_path is not None:
            self.save_script_index(script_index, source_path)
        if audit_action:
            self.audit(audit_action, audit_payload or {})
        return {
            "recreated": True,
            "deleted_files": deleted_files,
            "deleted_count": len([item for item in deleted_files if item.get("deleted") is True]),
            "script_index_reloaded": script_index is not None and source_path is not None,
        }

    def delete_database_files(self):
        base = Path(self.db_path)
        files = [
            base,
            base.with_name(base.name + "-wal"),
            base.with_name(base.name + "-shm"),
        ]
        deleted = []
        for source in files:
            if not source.exists():
                continue
            try:
                size = source.stat().st_size
                source.unlink()
                deleted.append({"file": source.name, "deleted": True, "size": size})
            except OSError as exc:
                deleted.append({"file": source.name, "deleted": False, "reason": exc.__class__.__name__})
        return deleted

    def vacuum(self):
        with self.connect() as conn:
            conn.execute("VACUUM")

    def audit(self, action, payload, session_id=None, month_id=None):
        with self.connect() as conn:
            self._audit_conn(conn, action, payload, session_id=session_id, month_id=month_id, now=utc_now())
            conn.commit()

    def _audit_conn(self, conn, action, payload, session_id=None, month_id=None, now=None):
        conn.execute(
            """
            INSERT INTO audit_logs (session_id, month_id, action, payload_json, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (session_id, month_id, action, json.dumps(payload, ensure_ascii=False), now or utc_now()),
        )

    def save_regression_run(self, run):
        session_id = regression_run_session_id(run)
        with self.connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO regression_runs (run_id, run_json, created_at, session_id) VALUES (?, ?, ?, ?)",
                (run["run_id"], json.dumps(run, ensure_ascii=False), utc_now(), session_id),
            )
            conn.commit()

    def save_model_call(self, call):
        with self.connect() as conn:
            self._save_model_call_conn(conn, call, utc_now())
            conn.commit()

    def _save_model_call_conn(self, conn, call, now):
        conn.execute(
            """
            INSERT OR REPLACE INTO model_call_ledger
            (call_id, session_id, month_id, phase, provider, model_label, model_id, source, status, call_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                call["call_id"],
                call["session_id"],
                call["month_id"],
                call.get("phase", "monthly_candidate"),
                call.get("provider", ""),
                call.get("model_label", ""),
                call.get("model_id", ""),
                call.get("source", ""),
                call.get("status", ""),
                json.dumps(call, ensure_ascii=False),
                now,
            ),
        )

    def persist_turn_bundle(self, bundle):
        now = utc_now()
        with self.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                self._save_model_call_conn(conn, bundle.model_call, now)
                self._insert_json_conn(
                    conn,
                    "monthly_turns",
                    bundle.turn_id,
                    bundle.candidate,
                    {
                        "session_id": bundle.session_id,
                        "month_id": bundle.month_id,
                        "year_month": bundle.year_month,
                        "committed": bundle.committed,
                    },
                    now,
                )
                self._insert_json_conn(
                    conn,
                    "validation_runs",
                    bundle.report["validation_id"],
                    bundle.report,
                    {
                        "session_id": bundle.session_id,
                        "month_id": bundle.month_id,
                        "frontend_commit_allowed": bundle.committed,
                    },
                    now,
                )
                if bundle.committed:
                    self._insert_json_conn(
                        conn,
                        "hard_state_snapshots",
                        "STATE-%s-%s" % (bundle.session_id, bundle.month_id),
                        bundle.hard_state,
                        {"session_id": bundle.session_id, "month_id": bundle.month_id, "year_month": bundle.year_month},
                        now,
                    )
                    self._insert_json_conn(
                        conn,
                        "state_deltas",
                        "DELTA-%s-%s" % (bundle.session_id, bundle.month_id),
                        bundle.state_delta,
                        {"session_id": bundle.session_id, "month_id": bundle.month_id},
                        now,
                    )
                    self._insert_ledger_items_conn(conn, "event_ledger", "event_id", bundle.session_id, bundle.month_id, bundle.event_ledger, now)
                    self._insert_ledger_items_conn(conn, "document_ledger", "document_id", bundle.session_id, bundle.month_id, bundle.document_ledger, now)
                    self._insert_ledger_items_conn(conn, "directive_ledger", "directive_id", bundle.session_id, bundle.month_id, bundle.directive_ledger, now)
                    self._insert_ledger_items_conn(conn, "numeric_flows", "flow_id", bundle.session_id, bundle.month_id, bundle.numeric_flows, now)
                    self._insert_ledger_items_conn(
                        conn,
                        "mechanism_invocation_ledger",
                        "invocation_id",
                        bundle.session_id,
                        bundle.month_id,
                        bundle.mechanism_invocation_ledger,
                        now,
                    )
                    self._audit_conn(
                        conn,
                        "REPUBLIC-UNION-ALIGNMENT-AUDIT",
                        bundle.republic_union_alignment_audit,
                        session_id=bundle.session_id,
                        month_id=bundle.month_id,
                        now=now,
                    )
                    if bundle.next_month_ordinal is not None:
                        self._update_session_month_conn(conn, bundle.session_id, bundle.next_month_ordinal)
                self._insert_json_conn(
                    conn,
                    "ui_projection",
                    "UI-%s-%s" % (bundle.session_id, bundle.month_id),
                    bundle.projection,
                    {"session_id": bundle.session_id, "month_id": bundle.month_id, "year_month": bundle.year_month},
                    now,
                )
                self._audit_conn(
                    conn,
                    "FRONTEND-COMMIT" if bundle.committed else "CANDIDATE-QUARANTINED",
                    bundle.frontend_commit_audit,
                    session_id=bundle.session_id,
                    month_id=bundle.month_id,
                    now=now,
                )
                self._audit_conn(
                    conn,
                    "TURN-CLOSURE-AUDIT",
                    bundle.turn_closure_audit,
                    session_id=bundle.session_id,
                    month_id=bundle.month_id,
                    now=now,
                )
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    def list_model_calls(self, session_id):
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT call_id, session_id, month_id, phase, provider, model_label, model_id, source, status, call_json, created_at
                FROM model_call_ledger
                WHERE session_id = ?
                ORDER BY created_at ASC
                """,
                (session_id,),
            ).fetchall()
        result = []
        for row in rows:
            data = dict(row)
            data["call"] = json.loads(data.pop("call_json"))
            result.append(data)
        return result


def regression_run_session_id(run):
    if not isinstance(run, dict):
        return ""
    direct = run.get("session_id")
    if direct:
        return str(direct)
    audit = run.get("audit") if isinstance(run.get("audit"), dict) else {}
    if audit.get("session_id"):
        return str(audit.get("session_id"))
    for key in ("results", "dynamic_results", "static_results"):
        rows = run.get(key)
        if not isinstance(rows, list):
            continue
        for row in rows:
            if isinstance(row, dict) and row.get("session_id"):
                return str(row.get("session_id"))
    return ""
