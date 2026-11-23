"""PFE Career Manager 2027 — Streamlit CRM for end-of-studies internship applications.

Local mode: private SQLite demo.
Cloud mode: Supabase Auth + PostgreSQL with owner-scoped RLS.
"""
from __future__ import annotations

from collections import Counter
from datetime import date, datetime
from html import escape
import os
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import streamlit as st

from backend import SQLiteRepository, SupabaseRepository, dashboard_stats, move_status, skills_match, utc_now
from seed import add_sofrecom, PROFILE_SKILLS

ROOT = Path(__file__).resolve().parent
STATUSES = ["À préparer", "Prête à postuler", "Envoyée", "Accusé reçu", "En attente", "Test technique", "Entretien RH", "Entretien technique", "Offre reçue", "Refus", "Retirée"]
OFFER_STATUSES = ["À analyser", "À postuler", "Postulée", "Écartée", "Expirée"]
DOMAINS = ["IA / GenAI", "Data Science", "Data Engineering", "ML Engineering", "Big Data", "IA / Data BI", "Autre"]
PAGES = ["Vue d'ensemble", "Offres PFE", "Dossier de candidature", "Pipeline", "Réponses & relances", "Compétences", "Paramètres"]

st.set_page_config(page_title="PFE Career Manager 2027", page_icon="🎯", layout="wide", initial_sidebar_state="expanded")
st.markdown("""
<style>
  .block-container {padding-top: 1.4rem; padding-bottom: 3rem; max-width: 1380px;}
  [data-testid="stSidebar"] {background: #FFFFFF; border-right: 1px solid #E7ECF3;}
  .hero {padding: 24px 27px; border: 1px solid #E8E9F4; border-radius: 18px;
        background:linear-gradient(120deg,#F3F1FF,#FBFCFF 65%); margin-bottom: 24px;}
  .hero h2 {margin:0; font-size:1.8rem; color:#19243C; letter-spacing:-.4px;}
  .hero p {margin:8px 0 0; color:#5D6883;}
  .offer {border:1px solid #E7ECF3; background:white; border-radius:14px;
          padding:18px 20px; margin:10px 0;}
  .company {font-weight:800; font-size:1.02rem; color:#1F2A44;}
  .subtitle {font-size:.91rem; color:#62708A; padding-top:4px;}
  .tag {display:inline-block; font-size:.75rem; padding:5px 9px; margin:5px 5px 0 0;
        background:#F0F1FF; color:#4842B4; border-radius:9px;}
  .hint {color:#64748B; font-size:.88rem;}
  [data-testid="stMetric"] {background:white; border:1px solid #E7ECF3; padding:17px; border-radius:14px;}
  [data-testid="stMetricValue"] {font-size:1.65rem;}
  .step {background:white; border:1px solid #E7ECF3; border-radius:14px; padding:13px;margin-bottom:10px;}
  .muted {color:#64748B;}
</style>
""", unsafe_allow_html=True)


def settings(key, default=""):
    if os.getenv(key):
        return os.getenv(key)
    try:
        return st.secrets.get(key, default)
    except Exception:
        return default


def notice(title, subtitle):
    st.markdown(f'<div class="hero"><h2>{escape(title)}</h2><p>{escape(subtitle)}</p></div>', unsafe_allow_html=True)


def fmt_date(value):
    return str(value)[:10] if value else "—"


def safe_link(label, url):
    if isinstance(url, str) and url.startswith(("https://", "http://")):
        st.link_button(label, url, use_container_width=True)


def skill_tags(skills):
    return "".join('<span class="tag">' + escape(str(skill)) + '</span>' for skill in (skills or []))


def get_repository():
    url, key = settings("SUPABASE_URL"), settings("SUPABASE_PUBLISHABLE_KEY")
    if url and key and "VOTRE_PROJECT_REF" not in url and "..." not in key:
        from supabase import create_client
        if "sb_client" not in st.session_state:
            st.session_state.sb_client = create_client(url, key)
        if "auth_uid" not in st.session_state:
            notice("Connexion privée", "Identifie-toi avec le compte utilisateur de ton projet Supabase.")
            with st.form("login"):
                email = st.text_input("Adresse email")
                password = st.text_input("Mot de passe", type="password")
                submit = st.form_submit_button("Se connecter", type="primary", use_container_width=True)
            if submit:
                try:
                    result = st.session_state.sb_client.auth.sign_in_with_password({"email": email, "password": password})
                    if not result.user:
                        st.error("Aucun utilisateur identifié.")
                    else:
                        st.session_state.auth_uid = str(result.user.id)
                        st.rerun()
                except Exception as exc:
                    st.error("Connexion refusée. Vérifie l'email, le mot de passe et la confirmation du compte.")
            st.stop()
        return SupabaseRepository(st.session_state.sb_client, st.session_state.auth_uid), "Supabase privé"
    local = ROOT / "local_data" / "pfe_career.sqlite3"
    repo = SQLiteRepository(local)
    if not repo.list("job_offers"):
        add_sofrecom(repo)
    return repo, "SQLite local"


try:
    repo, mode = get_repository()
except Exception as exc:
    st.error("Impossible d'ouvrir la base. Vérifie la configuration et le schéma SQL.")
    st.exception(exc)
    st.stop()


if "nav_target" in st.session_state:
    st.session_state.nav_widget = st.session_state.pop("nav_target")

with st.sidebar:
    st.markdown("## 🎯 PFE Career Manager")
    st.caption("TON ESPACE CANDIDATURES • 2027")
    st.divider()
    st.radio("Navigation", PAGES, key="nav_widget", label_visibility="collapsed")
    st.divider()
    st.caption(f"Base : {mode}")
    if mode == "SQLite local":
        st.info("Mode local privé : ne déploie pas cette configuration sur une URL publique.", icon="🔐")
    else:
        if st.button("Se déconnecter", use_container_width=True):
            try:
                st.session_state.sb_client.auth.sign_out()
            except Exception:
                pass
            st.session_state.pop("auth_uid", None)
            st.session_state.pop("sb_client", None)
            st.rerun()


def state_data():
    offers = repo.list("job_offers")
    applications = repo.list("applications")
    tasks = repo.list("tasks")
    by_offer = {row["offer_id"]: row for row in applications}
    by_id = {row["id"]: row for row in offers}
    return offers, applications, tasks, by_offer, by_id


def navigate(page: str, offer_id=None):
    if offer_id:
        st.session_state.selected_offer = offer_id
    st.session_state.nav_target = page
    st.rerun()


def render_offer(offer, app=None, compact=False):
    skills = offer.get("skills") or []
    if isinstance(skills, str):
        skills = [p.strip() for p in skills.split(",") if p.strip()]
    score, missing = skills_match(skills, PROFILE_SKILLS)
    st.markdown('''<div class="offer"><div class="company">''' + escape(offer.get("company") or "") +
       '''</div><div class="subtitle">''' + escape(offer.get("title") or "") +
       '''</div><p class="hint">📍 ''' + escape(", ".join(filter(None, [offer.get("city"), offer.get("country")]))) +
       ' · ' + escape(offer.get("channel") or "Canal à vérifier") +
       ' · ' + escape(app.get("status") if app else offer.get("status") or "Non postulée") + '</p>' +
       skill_tags(skills) + '</div>', unsafe_allow_html=True)
    return score, missing


def offer_details(offer, app):
    notice(offer.get("company", "Entreprise"), offer.get("title", "Offre"))
    a, b, c = st.columns(3)
    a.metric("Statut du dossier", app["status"] if app else "Non créé")
    b.metric("Priorité", offer.get("priority") or "—")
    c.metric("Date limite", fmt_date(offer.get("deadline")))
    score, missing = skills_match(offer.get("skills") or [], PROFILE_SKILLS)
    if score is not None:
        st.progress(score / 100, text=f"Couverture mots-clés CV : {score}% (heuristique, pas un score recruteur)")
        if missing:
            st.caption("Compétences à examiner : " + ", ".join(missing))
    st.markdown("### L'offre et le canal de candidature")
    cols = st.columns([1, 1, 1])
    with cols[0]:
        safe_link("🔗 Lire l'annonce", offer.get("source_url"))
    with cols[1]:
        safe_link("↗ Lien de candidature", offer.get("application_url"))
    with cols[2]:
        if offer.get("application_email"):
            st.markdown("**Email recruteur :** " + escape(offer["application_email"]))
    st.caption(f"Source vérifiée : {fmt_date(offer.get('source_checked_at'))} | Ville : {offer.get('city') or '—'}")
    with st.expander("Missions, exigences et notes", expanded=True):
        st.write("**Entreprise :**", offer.get("company_context") or "Informations sur l’entreprise à compléter.")
        safe_link("Site de l’entreprise", offer.get("company_website"))
        st.write(offer.get("description") or "Description à compléter à partir de l'annonce.")
        st.write("**Exigences :**", offer.get("requirements") or "Non précisées")
        st.write("**Notes :**", offer.get("notes") or "—")
    with st.expander("Modifier la priorité / le statut de l'offre"):
        with st.form("offer-status-"+offer["id"]):
            status = st.selectbox("Statut de l'offre", OFFER_STATUSES,
                    index=OFFER_STATUSES.index(offer.get("status")) if offer.get("status") in OFFER_STATUSES else 0)
            priority = st.selectbox("Priorité", ["Haute", "Moyenne", "Basse"],
                    index=["Haute", "Moyenne", "Basse"].index(offer.get("priority")) if offer.get("priority") in ["Haute", "Moyenne", "Basse"] else 1)
            if st.form_submit_button("Enregistrer"):
                repo.update("job_offers", offer["id"], {"status": status, "priority": priority})
                if app and status != offer.get("status"):
                    repo.insert("application_events", {"application_id":app["id"],"kind":"Offre",
                                 "detail":f"Statut offre : {offer.get('status')} → {status}", "happened_at":utc_now()})
                st.rerun()
    st.markdown("### Documents préparés")
    if app:
        if not app.get("submitted_at"):
            st.info("Cette candidature n'a PAS été envoyée. Les liens ci-dessous concernent uniquement des documents préparés.")
        l, m, n = st.columns(3)
        with l:
            safe_link("📄 CV adapté", app.get("cv_url"))
        with m:
            safe_link("✉️ Lettre de motivation", app.get("motivation_url"))
        with n:
            safe_link("📬 Brouillon email", app.get("draft_url"))
        with st.expander("Compléter les liens du dossier"):
            with st.form("doc" + app["id"]):
                cv = st.text_input("URL CV personnalisé", app.get("cv_url") or "")
                motivation = st.text_input("URL lettre", app.get("motivation_url") or "")
                draft = st.text_input("URL brouillon Gmail", app.get("draft_url") or "")
                notes = st.text_area("Notes", app.get("notes") or "")
                if st.form_submit_button("Enregistrer les liens"):
                    repo.update("applications", app["id"], {"cv_url": cv, "motivation_url": motivation, "draft_url": draft, "notes": notes})
                    repo.insert("application_events", {"application_id":app["id"], "kind":"Documents",
                             "detail":"Liens de documents actualisés.", "happened_at":utc_now()})
                    st.success("Documents mis à jour.")
                    st.rerun()
    else:
        st.info("Aucune candidature ouverte pour cette offre.")
        if st.button("Créer le dossier — Non postulé", type="primary"):
            repo.insert("applications", {"offer_id": offer["id"], "status": "À préparer"})
            st.rerun()
    st.markdown("### Email de candidature à personnaliser")
    email_subject = f"Candidature PFE 2027 – {offer.get('title','')[:75]}"
    text = (f"Madame, Monsieur,\n\nJe suis élève-ingénieur en 5e année, spécialisation IA et Data Science à l'EMSI Casablanca. "
            f"Je souhaite vous proposer ma candidature au sujet « {offer.get('title','')} ».\n\n"
            "Mon parcours combine la réalisation de solutions IA basées sur des LLM, l'analyse de données et le développement d'applications Python. "
            "Je serais ravi d'échanger sur les objectifs de ce stage de fin d'études.\n\n"
            "Vous trouverez ci-joints mon CV et ma lettre de motivation.\n\n"
            "Cordialement,\nBadreddine Iksi")
    subject = st.text_input("Objet", value=email_subject, key=f"subject-{offer['id']}")
    body = st.text_area("Texte proposé (à vérifier et adapter)", value=text, height=220, key=f"mail-{offer['id']}")
    st.download_button("📥 Exporter le message (.txt)", data=f"Objet : {subject}\n\n{body}", file_name=f"mail_{offer['code']}.txt", mime="text/plain")
    if offer.get("application_email"):
        mailto = f"mailto:{quote(offer['application_email'], safe='@._+-')}?subject={quote(subject)}&body={quote(body)}"
        st.markdown(f"[Ouvrir dans ton client email]({mailto})")
    st.caption("L'application ne transmet aucun email. Vérifie les pièces jointes avant l'envoi.")
    if app:
        st.markdown("### Statut et historique")
        current = app["status"]
        with st.form("stage" + app["id"]):
            new = st.selectbox("Étape", STATUSES, index=STATUSES.index(current) if current in STATUSES else 0)
            confirmed = st.checkbox("Je confirme avoir réellement envoyé cette candidature") if not app.get("submitted_at") else False
            submit = st.form_submit_button("Enregistrer le statut", type="primary")
        if submit:
            try:
                move_status(repo, app, new, confirmed_sent=confirmed)
                st.success("Étape enregistrée.")
                st.rerun()
            except ValueError as exc:
                st.warning(str(exc))
        events = [e for e in repo.list("application_events") if e["application_id"] == app["id"]]
        for event in events[:10]:
            st.markdown(f'<div class="step"><b>{escape(event.get("kind") or "Action")}</b> '
                        f'<span class="muted">{escape(fmt_date(event.get("happened_at")))}</span><br>'
                        f'{escape(event.get("detail") or "")}</div>', unsafe_allow_html=True)


def page_dashboard():
    offers, apps, tasks, by_offer, by_id = state_data()
    notice("Ton espace PFE 2027", "Toutes les offres, candidatures et relances, au même endroit.")
    summary = dashboard_stats(offers, apps, tasks, date.today().isoformat())
    cols = st.columns(6)
    for col, (label, value) in zip(cols, summary.items()):
        col.metric(label.capitalize(), value)
    st.markdown("### Priorités du moment")
    unsent = [o for o in offers if not by_offer.get(o["id"], {}).get("submitted_at") and o.get("status") not in {"Écartée", "Expirée"}]
    if not unsent:
        st.success("Aucune offre à préparer dans la base.")
    for offer in unsent[:6]:
        a,b = st.columns([5,1])
        with a:
            render_offer(offer, by_offer.get(offer["id"]), compact=True)
        with b:
            if st.button("Ouvrir", key="dash-"+offer["id"], use_container_width=True):
                navigate("Dossier de candidature", offer["id"])
    st.markdown("### Répartition des candidatures")
    counts = Counter(a.get("status", "Inconnu") for a in apps)
    if counts:
        st.bar_chart(pd.DataFrame({"statut":list(counts), "nombre":list(counts.values())}).set_index("statut"), horizontal=True, color="#7772E8")
    else:
        st.info("Les statistiques apparaîtront après création des dossiers.")


def page_offers():
    offers, apps, _, by_offer, _ = state_data()
    notice("Offres PFE", "Les offres détectées, leurs exigences et leur canal de candidature.")
    with st.expander("＋ Ajouter une offre vérifiée"):
        with st.form("new-offer", clear_on_submit=True):
            col1, col2 = st.columns(2)
            code = col1.text_input("Identifiant unique (ex. OFF-002)")
            company = col2.text_input("Entreprise")
            title = st.text_input("Intitulé du poste")
            c1,c2,c3 = st.columns(3)
            domain = c1.selectbox("Domaine", DOMAINS)
            city = c2.text_input("Ville")
            priority = c3.selectbox("Priorité", ["Haute", "Moyenne", "Basse"], index=1)
            source = st.text_input("Lien source de l'annonce")
            website = st.text_input("Site de l’entreprise (facultatif)")
            company_context = st.text_area("À propos de l’entreprise (source vérifiée)")
            c4,c5 = st.columns(2)
            channel = c4.selectbox("Canal", ["Lien externe", "LinkedIn", "Email", "Autre"])
            email = c5.text_input("Email de candidature (si applicable)")
            application_url = st.text_input("Lien direct de candidature (si différent de l'annonce)")
            skills = st.text_input("Compétences, séparées par des virgules")
            description = st.text_area("Description / missions")
            requirements = st.text_area("Exigences")
            if st.form_submit_button("Enregistrer l'offre", type="primary"):
                if not code.strip() or not company.strip() or not title.strip() or not source.startswith("https://"):
                    st.warning("Identifiant, entreprise, poste et URL HTTPS de source sont requis.")
                elif any(o["code"] == code.strip() or (o.get("source_url") == source.strip() and o.get("title") == title.strip()) for o in offers):
                    st.warning("Cette offre semble déjà enregistrée.")
                else:
                    repo.insert("job_offers", {"code":code.strip(), "company":company.strip(), "title":title.strip(),
                            "domain":domain,"city":city.strip(),"country":"Maroc", "company_website": website.strip(),
                            "company_context": company_context.strip(), "priority":priority,"source_url":source.strip(),
                            "channel":channel,"application_email":email.strip(), "application_url":application_url.strip(),
                            "skills":[x.strip() for x in skills.split(",") if x.strip()],
                            "description":description,"requirements":requirements,
                            "status":"À analyser", "verified":False})
                    st.success("Offre enregistrée.")
                    st.rerun()
    search, domain, status = st.columns([2,1,1])
    query = search.text_input("Recherche", placeholder="Entreprise, sujet ou compétence")
    domains = ["Tous"] + sorted(set(o.get("domain") or "Autre" for o in offers))
    domain_value = domain.selectbox("Domaine", domains)
    status_value = status.selectbox("Statut", ["Tous"]+OFFER_STATUSES)
    filtered = []
    for offer in offers:
        corpus = " ".join([offer.get("company") or "", offer.get("title") or "", " ".join(offer.get("skills") or [])]).casefold()
        if (query.casefold() in corpus and (domain_value=="Tous" or offer.get("domain")==domain_value)
                and (status_value=="Tous" or offer.get("status")==status_value)):
            filtered.append(offer)
    st.caption(f"{len(filtered)} offre(s) affichée(s)")
    for offer in filtered:
        a,b = st.columns([5,1])
        with a:
            render_offer(offer, by_offer.get(offer["id"]))
        with b:
            st.write("")
            if st.button("Voir dossier", key="offer-"+offer["id"], use_container_width=True):
                navigate("Dossier de candidature", offer["id"])
    if not filtered:
        st.info("Aucune offre ne correspond à la recherche.")


def page_dossier():
    offers, apps, _, by_offer, by_id = state_data()
    if not offers:
        st.info("Ajoute une offre pour commencer.")
        return
    keys = [o["id"] for o in offers]
    preferred = st.session_state.get("selected_offer")
    options = {o["id"]: f"{o['company']} · {o['title']}" for o in offers}
    selected = st.selectbox("Choisir une offre", keys, index=keys.index(preferred) if preferred in keys else 0,
                            format_func=lambda x: options[x])
    st.session_state.selected_offer = selected
    offer_details(by_id[selected], by_offer.get(selected))


def page_pipeline():
    offers, apps, _, by_offer, by_id = state_data()
    notice("Pipeline des candidatures", "La date d'envoi fait foi. Une offre préparée ne compte jamais comme envoyée.")
    columns = st.columns(4)
    groups = [
        ("À préparer / Prêtes", {"À préparer", "Prête à postuler"}),
        ("Envoyées / En attente", {"Envoyée", "Accusé reçu", "En attente"}),
        ("Tests / Entretiens", {"Test technique", "Entretien RH", "Entretien technique"}),
        ("Résultats", {"Offre reçue", "Refus", "Retirée"}),
    ]
    for col, (title, statuses) in zip(columns, groups):
        with col:
            items = [app for app in apps if app["status"] in statuses]
            st.markdown(f"**{title}** · {len(items)}")
            for app in items:
                offer = by_id.get(app["offer_id"], {})
                with st.container(border=True):
                    st.markdown(f"**{offer.get('company','Entreprise')}**")
                    st.caption(offer.get("title", "Offre inconnue"))
                    st.caption(f"Statut : {app['status']}")
                    st.caption(f"Envoi : {fmt_date(app.get('submitted_at'))}")
                    if st.button("Ouvrir", key="kan-"+app["id"], use_container_width=True):
                        navigate("Dossier de candidature", app["offer_id"])
    untracked = [o for o in offers if o["id"] not in by_offer]
    if untracked:
        st.markdown(f"**Offres sans dossier :** {len(untracked)}")
        st.caption("Tu peux créer leur dossier depuis la page « Dossier de candidature ».")


def page_followups():
    offers, apps, tasks, _, by_id = state_data()
    notice("Réponses et relances", "Retrouver l'historique des échanges, les délais et les prochaines actions.")
    st.info("Synchronisation Gmail automatique : non activée. Les emails consignés ici sont saisis manuellement pour le MVP.")
    st.markdown("### Candidatures envoyées")
    sent = [a for a in apps if a.get("submitted_at")]
    for app in sent:
        offer = by_id.get(app["offer_id"], {})
        with st.expander(f"{offer.get('company','Entreprise')} — {app['status']}"):
            st.caption(f"Envoyée le {fmt_date(app.get('submitted_at'))} · Relance : {fmt_date(app.get('followup_at'))}")
            with st.form("relance-"+app["id"]):
                today = date.today()
                follow = st.date_input("Prochaine relance", value=date.fromisoformat(app["followup_at"][:10]) if app.get("followup_at") else today)
                if st.form_submit_button("Enregistrer la date"):
                    repo.update("applications", app["id"], {"followup_at":follow.isoformat()})
                    st.success("Date enregistrée.")
                    st.rerun()
            st.markdown("**Échanges enregistrés**")
            messages = [m for m in repo.list("email_threads") if m["application_id"] == app["id"]]
            for m in messages:
                st.caption(f"{fmt_date(m.get('received_at'))} · {m.get('sender') or 'Interlocuteur'} · {m.get('subject') or 'Message'}")
                st.write(m.get("summary") or "")
                safe_link("Ouvrir l'email", m.get("thread_url"))
            with st.form("email-"+app["id"], clear_on_submit=True):
                sender = st.text_input("Expéditeur")
                subject = st.text_input("Objet de l'email")
                url = st.text_input("Lien du fil Gmail")
                summary = st.text_area("Résumé")
                if st.form_submit_button("Ajouter un échange"):
                    repo.insert("email_threads", {"application_id":app["id"],"sender":sender,"subject":subject,
                          "thread_url":url,"summary":summary,"direction":"reçu","received_at":utc_now()})
                    repo.update("applications", app["id"], {"last_contact_at": utc_now()})
                    repo.insert("application_events", {"application_id":app["id"],"kind":"Email reçu (manuel)",
                         "detail":subject[:240],"happened_at":utc_now()})
                    st.rerun()
    if not sent:
        st.info("Aucune candidature envoyée. Le suivi débutera après confirmation réelle de l'envoi.")
    st.divider()
    st.markdown("### Actions à accomplir")
    with st.form("add-task", clear_on_submit=True):
        title = st.text_input("Nouvelle action", placeholder="Relancer l'entreprise, préparer un entretien...")
        due = st.date_input("Échéance", value=date.today())
        associated = st.selectbox("Candidature liée", [None]+[a["id"] for a in apps],
                                  format_func=lambda x: "Général" if x is None else (by_id.get(next((a["offer_id"] for a in apps if a["id"]==x),""),{}).get("company","Candidature")))
        if st.form_submit_button("Ajouter"):
            if title.strip():
                repo.insert("tasks", {"title":title.strip(),"due_at":due.isoformat(),"application_id":associated,"status":"À faire"})
                st.rerun()
    for task in tasks:
        a,b,c = st.columns([5,2,1])
        a.write(f"{'✅' if task.get('status')=='Terminée' else '⬜'} {task['title']}")
        b.caption(fmt_date(task.get("due_at")))
        if c.button("Terminer", key="task-"+task["id"], disabled=task.get("status")=="Terminée"):
            repo.update("tasks",task["id"],{"status":"Terminée"})
            st.rerun()


def page_skills():
    offers, _, _, _, _ = state_data()
    notice("Compétences du marché", "Compter les technologies explicitement mentionnées dans les offres sauvegardées.")
    counter = Counter()
    for o in offers:
        counter.update(set(str(x).strip() for x in (o.get("skills") or []) if str(x).strip()))
    if not counter:
        st.info("Les données apparaîtront après ajout d'offres.")
        return
    df = pd.DataFrame(counter.most_common(), columns=["Compétence", "Nombre d'offres"])
    st.bar_chart(df.set_index("Compétence"), horizontal=True, color="#7772E8")
    st.dataframe(df, hide_index=True, use_container_width=True)
    st.caption("Il s'agit d'un comptage des mots-clés renseignés, pas d'une mesure exhaustive du marché.")


def page_settings():
    notice("Paramètres", "Base de données, sécurité et import des données.")
    st.write(f"**Mode actuel :** {mode}")
    if mode == "SQLite local":
        st.warning("SQLite est uniquement destiné à une exécution locale sur ton Mac. Pour le cloud, configure Supabase Auth et le schéma SQL avant de déployer.")
        st.code("uv run streamlit run app.py", language="bash")
    else:
        st.success("Connecté avec Supabase Auth et les politiques RLS de la base.")
    st.markdown("#### Offre de référence Sofrecom")
    if st.button("Importer Sofrecom DATA-09 (NON postulée)", use_container_width=True):
        offer, created = add_sofrecom(repo)
        if created:
            st.success("Offre et candidature préparée importées. Aucun envoi n'est enregistré.")
        else:
            st.info("Offre déjà présente : aucun doublon créé.")
        st.rerun()
    st.markdown("#### Intégrations prévues")
    st.write("- Gmail : recherche des réponses et rattachement par fil, à configurer avec autorisation.")
    st.write("- ChatGPT : ajout d'offres et de documents via la connexion Supabase du projet.")
    st.write("- Génération de CV/LM : validation humaine et documents privés, non automatisée dans ce MVP.")
    st.caption("Aucun mot de passe, token Gmail ou clé secrète n'est nécessaire au mode démo.")


PAGE_FUNCS = {
    "Vue d'ensemble": page_dashboard,
    "Offres PFE": page_offers,
    "Dossier de candidature": page_dossier,
    "Pipeline": page_pipeline,
    "Réponses & relances": page_followups,
    "Compétences": page_skills,
    "Paramètres": page_settings,
}
try:
    PAGE_FUNCS[st.session_state.nav_widget]()
except Exception as exc:
    st.error("Une opération a échoué. Tes données déjà enregistrées ne sont pas supprimées.")
    st.exception(exc)
