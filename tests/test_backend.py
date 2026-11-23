from datetime import date, timedelta
import pytest
from backend import SQLiteRepository, dashboard_stats, move_status, skills_match
from seed import add_sofrecom


def make_repo(tmp_path):
    return SQLiteRepository(tmp_path / "test.sqlite3")


def test_seed_is_idempotent_and_unsent(tmp_path):
    repo = make_repo(tmp_path)
    first, created = add_sofrecom(repo)
    second, created_again = add_sofrecom(repo)
    apps = repo.list("applications")
    assert created and not created_again
    assert first["id"] == second["id"]
    assert len(repo.list("job_offers")) == len(apps) == 1
    assert apps[0]["status"] == "À préparer"
    assert apps[0]["submitted_at"] is None
    assert len(repo.list("application_events")) == 1


def test_sent_requires_explicit_confirmation(tmp_path):
    repo = make_repo(tmp_path)
    add_sofrecom(repo)
    app = repo.list("applications")[0]
    with pytest.raises(ValueError):
        move_status(repo, app, "Envoyée")
    assert repo.list("applications")[0]["submitted_at"] is None
    assert repo.list("job_offers")[0]["status"] == "À postuler"
    move_status(repo, app, "Envoyée", confirmed_sent=True)
    changed = repo.list("applications")[0]
    assert changed["status"] == "Envoyée"
    assert changed["submitted_at"] is not None
    assert repo.list("job_offers")[0]["status"] == "Postulée"
    assert dashboard_stats(repo.list("job_offers"), repo.list("applications"), [], date.today().isoformat())["envoyées"] == 1


def test_followup_count_is_not_inflated(tmp_path):
    repo = make_repo(tmp_path)
    add_sofrecom(repo)
    app = repo.list("applications")[0]
    repo.update("applications", app["id"], {"followup_at": (date.today()-timedelta(days=3)).isoformat()})
    metrics = dashboard_stats(repo.list("job_offers"), repo.list("applications"), [], date.today().isoformat())
    assert metrics["envoyées"] == 0
    assert metrics["relances"] == 0
    move_status(repo, repo.list("applications")[0], "Envoyée", confirmed_sent=True)
    metrics = dashboard_stats(repo.list("job_offers"), repo.list("applications"), [], date.today().isoformat())
    assert metrics["relances"] == 1
    move_status(repo, repo.list("applications")[0], "Refus")
    metrics = dashboard_stats(repo.list("job_offers"), repo.list("applications"), [], date.today().isoformat())
    assert metrics["relances"] == 0


def test_skill_coverage_is_deterministic():
    assert skills_match(["Python", "LLM", "Power BI"], ["python", "LLM", "SQL"]) == (67, ["power bi"])
    assert skills_match([], ["Python"]) == (None, [])


def test_private_rows_and_invalid_tables(tmp_path):
    repo = make_repo(tmp_path)
    with pytest.raises(ValueError):
        repo.list("sqlite_master")
    add_sofrecom(repo)
    repo.update("job_offers", repo.list("job_offers")[0]["id"], {"priority":"Basse", "user_id":"wrong"})
    assert repo.list("job_offers")[0]["priority"] == "Basse"
    assert repo.list("job_offers")[0]["user_id"] == "local-demo"


def test_applicant_cannot_jump_to_interview_without_sending(tmp_path):
    repo = make_repo(tmp_path)
    add_sofrecom(repo)
    app = repo.list("applications")[0]
    with pytest.raises(ValueError):
        move_status(repo, app, "Entretien RH")
    assert repo.list("applications")[0]["submitted_at"] is None
    assert repo.list("application_events")[0]["kind"] == "Préparation"


def test_statistical_counts_on_multiple_offers(tmp_path):
    repo = make_repo(tmp_path)
    add_sofrecom(repo)
    offer2 = repo.insert("job_offers", {"code":"OFF-002", "company":"Entreprise exemple", "title":"Data Science PFE", "status":"À analyser"})
    app2 = repo.insert("applications", {"offer_id":offer2["id"], "status":"À préparer"})
    move_status(repo, app2, "Envoyée", confirmed_sent=True)
    res = dashboard_stats(repo.list("job_offers"), repo.list("applications"), [], date.today().isoformat())
    assert res == {"offres":2,"à postuler":1,"envoyées":1,"entretiens":0,"relances":0,"tâches":0}


def test_supabase_ddl_has_rls_for_all_exposed_tables():
    from pathlib import Path
    ddl = (Path(__file__).resolve().parents[1] / "db" / "schema_supabase.sql").read_text()
    for table in ("job_offers", "applications", "application_events", "documents", "email_threads", "tasks"):
        assert f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY" in ddl
    assert 'FOREIGN KEY(user_id, application_id)' in ddl
    assert 'WITH CHECK (user_id = (SELECT auth.uid()))' in ddl
    assert 'GRANT SELECT, INSERT, UPDATE, DELETE' in ddl
