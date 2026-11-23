"""One vetted public offer; NEVER claims a user applied to it."""

SOFRECOM_OFFER = {
    "code": "OFF-001", "company": "Sofrecom Maroc",
    "title": "DATA-09 — Assistant IA de pilotage de la productivité télécom",
    "domain": "IA / Data BI", "city": "Rabat", "country": "Maroc",
    "company_website": "https://www.sofrecom.com",
    "company_context": "Sofrecom est une entreprise de conseil et d’ingénierie spécialisée dans les télécommunications, filiale du groupe Orange.",
    "source_url": "https://ma.linkedin.com/jobs/view/campagne-de-stage-pfe-2027-at-sofrecom-maroc-4490327145",
    "application_url": "",
    "application_email": "recrutement.stage@sofrecom.com",
    "channel": "Email", "skills": ["Python", "Power BI", "LLM"],
    "description": "Sujet DATA-09, pilotage de la productivité télécom par assistant IA. PFE de 6 mois, démarrage annoncé en février 2027.",
    "requirements": "Python, Power BI, modèles de langage (LLM). Vérifier les détails et les éventuelles échéances sur l'annonce.",
    "priority": "Haute", "deadline": None, "status": "À postuler", "verified": True,
    "source_checked_at": "2026-11-23",
    "notes": "Source vérifiée le 23/11/2026. L'annonce en ligne ne garantit pas que les recrutements soient encore ouverts. Ne jamais présumer l'envoi.",
}
SOFRECOM_APP = {
    "status": "À préparer", "submitted_at": None,
    "cv_url": "https://docs.google.com/document/d/1YaadMt6bHQQENM7iNqlhgkVSdRRikKlruSBo8-7Hd6w/edit",
    "motivation_url": "https://docs.google.com/document/d/1NN4YagWMRYtiuBocEzu4VAuBILRFC-7jy9eqeE8DaPw/edit",
    "draft_url": "https://mail.google.com/mail/u/?authuser=iksibadr4%40gmail.com#all/1a203f6cd5f27520",
    "notes": "Dossier préparé ; email NON envoyé. Pièces jointes à ajouter et vérifier.",
}
PROFILE_SKILLS = [
    "Python", "SQL", "Machine Learning", "Deep Learning", "NLP", "LLM", "RAG",
    "LangChain", "FastAPI", "Docker", "Power BI", "Tableau", "PostgreSQL",
    "React", "Git", "Neo4j", "ChromaDB", "ETL", "Streamlit",
]


def add_sofrecom(repo):
    existing = next((x for x in repo.list("job_offers") if x["code"] == "OFF-001"
                     or x.get("source_url") == SOFRECOM_OFFER["source_url"]), None)
    if existing:
        return existing, False
    offer = repo.insert("job_offers", SOFRECOM_OFFER)
    app = repo.insert("applications", {"offer_id": offer["id"], **SOFRECOM_APP})
    repo.insert("application_events", {
        "application_id": app["id"], "kind": "Préparation",
        "detail": "Candidature préparée, non envoyée.",
        "happened_at": "2026-11-23T00:00:00+00:00",
    })
    return offer, True
