"""Database adapters for PFE Career Manager. No credentials are stored in source files."""
from __future__ import annotations

from datetime import datetime, timezone
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

TABLES = {"job_offers", "applications", "application_events", "documents", "email_threads", "tasks"}


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class SQLiteRepository:
    """Private, single-user local preview. Never expose this mode on a public server."""

    def __init__(self, path: str | Path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as con:
            con.executescript("""
            PRAGMA foreign_keys = ON;
            CREATE TABLE IF NOT EXISTS job_offers (
                id TEXT PRIMARY KEY, user_id TEXT NOT NULL, code TEXT NOT NULL,
                company TEXT NOT NULL, title TEXT NOT NULL, domain TEXT,
                city TEXT, country TEXT, company_website TEXT, company_context TEXT,
                source_url TEXT, application_url TEXT,
                application_email TEXT, channel TEXT, skills TEXT DEFAULT '[]',
                description TEXT, requirements TEXT, priority TEXT DEFAULT 'Moyenne',
                deadline TEXT, status TEXT DEFAULT 'À analyser', verified INTEGER DEFAULT 0,
                source_checked_at TEXT, notes TEXT, created_at TEXT NOT NULL,
                UNIQUE(user_id, code)
            );
            CREATE TABLE IF NOT EXISTS applications (
                id TEXT PRIMARY KEY, user_id TEXT NOT NULL, offer_id TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'À préparer', submitted_at TEXT,
                last_contact_at TEXT, followup_at TEXT, cv_url TEXT,
                motivation_url TEXT, draft_url TEXT, notes TEXT, created_at TEXT NOT NULL,
                UNIQUE(user_id, offer_id),
                FOREIGN KEY(offer_id) REFERENCES job_offers(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS application_events (
                id TEXT PRIMARY KEY, user_id TEXT NOT NULL,
                application_id TEXT NOT NULL, kind TEXT NOT NULL, detail TEXT,
                happened_at TEXT NOT NULL, created_at TEXT NOT NULL,
                FOREIGN KEY(application_id) REFERENCES applications(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY, user_id TEXT NOT NULL,
                application_id TEXT NOT NULL, kind TEXT, url TEXT NOT NULL,
                label TEXT, created_at TEXT NOT NULL,
                FOREIGN KEY(application_id) REFERENCES applications(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS email_threads (
                id TEXT PRIMARY KEY, user_id TEXT NOT NULL,
                application_id TEXT NOT NULL, thread_url TEXT, sender TEXT,
                subject TEXT, direction TEXT, received_at TEXT, summary TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY(application_id) REFERENCES applications(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY, user_id TEXT NOT NULL,
                application_id TEXT, title TEXT NOT NULL, due_at TEXT,
                status TEXT DEFAULT 'À faire', notes TEXT, created_at TEXT NOT NULL,
                FOREIGN KEY(application_id) REFERENCES applications(id) ON DELETE SET NULL
            );
            """)
        self.user_id = "local-demo"

    @contextmanager
    def _connect(self):
        con = sqlite3.connect(self.path, timeout=10)
        try:
            con.row_factory = sqlite3.Row
            con.execute("PRAGMA foreign_keys = ON")
            with con:
                yield con
        finally:
            con.close()

    def list(self, table: str):
        self._check(table)
        with self._connect() as con:
            data = con.execute(
                f'SELECT * FROM {table} WHERE user_id = ? ORDER BY created_at DESC, id DESC',
                (self.user_id,),
            ).fetchall()
        return [self._decode(dict(row)) for row in data]

    def insert(self, table: str, payload: dict):
        self._check(table)
        row = {**payload, "id": str(uuid4()), "user_id": self.user_id,
               "created_at": utc_now()}
        row = self._encode(row)
        cols = list(row)
        with self._connect() as con:
            con.execute(
                f'INSERT INTO {table} ({",".join(cols)}) VALUES ({",".join("?" for _ in cols)})',
                tuple(row.values()),
            )
        return self._decode(row)

    def update(self, table: str, row_id: str, payload: dict):
        self._check(table)
        payload = {key: val for key, val in payload.items() if key not in {"id", "user_id", "created_at"}}
        if not payload:
            return None
        row = self._encode(payload)
        with self._connect() as con:
            result = con.execute(
                f'UPDATE {table} SET {", ".join(f"{key} = ?" for key in row)} WHERE id = ? AND user_id = ?',
                (*row.values(), row_id, self.user_id),
            )
        return result.rowcount

    def _check(self, table: str):
        if table not in TABLES:
            raise ValueError(f"Table not allowed: {table}")

    @staticmethod
    def _encode(row):
        return {key: json.dumps(value, ensure_ascii=False) if isinstance(value, list) else value
                for key, value in row.items()}

    @staticmethod
    def _decode(row):
        if isinstance(row.get("skills"), str):
            try:
                row["skills"] = json.loads(row["skills"])
            except json.JSONDecodeError:
                row["skills"] = []
        return row


class SupabaseRepository:
    """Authenticated user-scoped DB operations; RLS is mandatory on every table."""

    def __init__(self, client, user_id: str):
        self.client, self.user_id = client, user_id

    def list(self, table: str):
        self._check(table)
        response = (self.client.table(table).select("*")
                    .eq("user_id", self.user_id).order("created_at", desc=True).execute())
        return response.data or []

    def insert(self, table: str, payload: dict):
        self._check(table)
        row = {**payload, "user_id": self.user_id}
        result = self.client.table(table).insert(row).execute()
        if not result.data:
            raise RuntimeError("Insertion non confirmée par Supabase")
        return result.data[0]

    def update(self, table: str, row_id: str, payload: dict):
        self._check(table)
        row = {key: val for key, val in payload.items() if key not in {"id", "user_id", "created_at"}}
        result = (self.client.table(table).update(row).eq("id", row_id)
                  .eq("user_id", self.user_id).execute())
        return len(result.data or [])

    def _check(self, table: str):
        if table not in TABLES:
            raise ValueError(f"Table not allowed: {table}")


def move_status(repo, app: dict, next_status: str, confirmed_sent: bool = False):
    """Never mark as sent without explicit confirmation from the user."""
    after_sent = {"Envoyée", "Accusé reçu", "En attente", "Test technique",
                  "Entretien RH", "Entretien technique", "Offre reçue", "Refus"}
    if next_status in after_sent and not app.get("submitted_at") and not confirmed_sent:
        raise ValueError("Confirme l'envoi réel avant de passer à une étape de recrutement.")
    update = {"status": next_status}
    if next_status in after_sent and not app.get("submitted_at"):
        update["submitted_at"] = utc_now()
    repo.update("applications", app["id"], update)
    if next_status in after_sent:
        repo.update("job_offers", app["offer_id"], {"status": "Postulée"})
    if next_status != app["status"]:
        repo.insert("application_events", {
            "application_id": app["id"], "kind": "Changement de statut",
            "detail": f'{app["status"]} → {next_status}', "happened_at": utc_now(),
        })
    return update


def dashboard_stats(offers: list, applications: list, tasks: list, today: str):
    submitted = [app for app in applications if app.get("submitted_at")]
    followups = [app for app in submitted
                 if app.get("followup_at") and app["followup_at"][:10] <= today
                 and app.get("status") not in {"Refus", "Offre reçue", "Retirée"}]
    return {
        "offres": len(offers),
        "à postuler": sum(o.get("status") in {"À postuler", "À analyser"} for o in offers),
        "envoyées": len(submitted),
        "entretiens": sum(a.get("status") in {"Entretien RH", "Entretien technique"} for a in submitted),
        "relances": len(followups),
        "tâches": sum(t.get("status") != "Terminée" for t in tasks),
    }


def skills_match(required: list, known: list):
    """Deterministic keyword coverage only, not a learned AI score."""
    requested = {str(x).strip().casefold() for x in required if str(x).strip()}
    owned = {str(x).strip().casefold() for x in known if str(x).strip()}
    if not requested:
        return None, []
    return round(100 * len(requested & owned) / len(requested)), sorted(requested - owned)
