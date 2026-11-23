# PFE Career Manager 2027 🎯

Une application Streamlit de suivi des offres de stage PFE : dossiers individualisés, CV/LM, liens de candidature, étapes de recrutement, relances et compétences. **Aucune candidature n'est envoyée automatiquement.**

## Démarrage sur Mac (mode local)

**Le plus simple :** ouvre un Terminal dans ce dossier et exécute `zsh run_mac.command`. Le script utilise `uv`, installe les dépendances dans `.venv` et démarre Streamlit (une connexion internet est nécessaire lors de la première installation).

Alternative manuelle :

```bash
cd PFE_Career_Manager_2027
uv venv --python 3.13
uv pip install -r requirements.txt
.venv/bin/streamlit run app.py
```

Si tu préfères ne pas utiliser `uv`, lance :

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Ouvre l'URL locale affichée par Streamlit, en général `http://localhost:8501`.

**Mode SQLite local :** sans configuration Supabase, le fichier `local_data/pfe_career.sqlite3` est créé automatiquement et une offre **Sofrecom DATA-09 (NON postulée)** est ajoutée pour démonstration. Les données persistent entre redémarrages de l'application. Le mode local n'a **pas d'authentification** : il faut impérativement le réserver à ton propre ordinateur, et ne pas le déployer publiquement.

## Basculer vers Supabase privé

1. Créer un **nouveau** projet dans une organisation Supabase que tu contrôles. Le compte connecté à ChatGPT ne contient actuellement aucun projet.
2. Depuis **Supabase > SQL Editor**, exécuter `db/schema_supabase.sql` (six tables, clés étrangères de même propriétaire et politiques RLS).
3. Depuis **Authentication > Users**, créer ton compte ou activer les inscriptions email. Avec la confirmation email activée, vérifier ton adresse avant de te connecter.
4. Copier `.streamlit/secrets.example.toml` vers `.streamlit/secrets.toml` et y renseigner l'URL du projet et sa **clé publishable**. Ne jamais copier une clé secret/service_role dans l'application.
5. Redémarrer Streamlit et se connecter depuis l'interface. Dans Paramètres, cliquer sur **Importer Sofrecom DATA-09 (NON postulée)** pour créer son dossier dans la base cloud.
6. Pour un déploiement, placer ces secrets dans le coffre de secrets de la plateforme, garder le dépôt privé et vérifier les règles de visibilité et d'accès de l'hébergement.

> Le mode SQLite et le mode Supabase sont deux bases distinctes. Le MVP ne réalise pas encore la migration automatique des données du fichier SQLite local vers Supabase.

### Données et sécurité

- Chaque ligne Supabase possède `user_id` et une politique RLS basée sur `auth.uid()`.
- Les liens vers des documents privés Google Docs sont affichés ; les autorisations Drive restent à gérer dans Drive.
- La clé publishable est destinée au client authentifié ; **jamais de clé service_role**.
- Ne pas exposer le SQLite local sur Streamlit Community Cloud ; ce mode ne comprend aucun compte utilisateur.
- Pour garantir une session privée en cloud, le login Supabase est requis avant d'accéder aux données.
- Les pièces jointes Gmail doivent être vérifiées et attachées par l'utilisateur.

## Pages

| Page | Utilité |
|---|---|
| Vue d'ensemble | KPI, offres à préparer, répartition des statuts |
| Offres PFE | Ajouter et rechercher des offres, dédoublonner par source/titre |
| Dossier de candidature | Offre, matching **par mots-clés**, liens CV/LM/brouillon, email modifiable, statut, historique |
| Pipeline | Vue en 4 colonnes des dossiers |
| Réponses & relances | Échéances, événements saisis manuellement, actions |
| Compétences | Comptage des technologies explicitement inscrites |
| Paramètres | Mode DB, import Sofrecom, limites des intégrations |

## Flux recommandés

- **ChatGPT** : ajoute des offres vérifiées, prépare CV/LM et brouillons ; avec la connexion Supabase au bon projet, il peut modifier les enregistrements.
- **Utilisateur** : relit CV/LM et pièces jointes, envoie par email ou sur le site, puis **confirme explicitement l'envoi**.
- **Tracker** : conserve le statut, la date et un événement d'historique ; les relances sont calculées uniquement pour les candidatures réellement envoyées.
- **Gmail** : une synchronisation automatique n'est **pas** incluse dans le MVP. Le registre des réponses est manuel. Une tâche planifiée et des autorisations dédiées seront nécessaires pour l'automatisation.
- **Matching** : pourcentage transparent de mots-clés communs, **pas** une notation IA ni une probabilité de recrutement.

## Tests

```bash
uv run --with pytest pytest -q
```

Les tests vérifient le non-envoi initial, la confirmation d'envoi, le comptage des relances et les calculs de correspondance.

## Structure

```
app.py                   # Interface Streamlit
backend.py               # Adaptateurs SQLite et Supabase
seed.py                  # Offre Sofrecom et liens des dossiers préparés
db/schema_supabase.sql   # PostgreSQL + RLS
.streamlit/config.toml   # Thème visuel
.streamlit/secrets.example.toml
requirements.txt
tests/test_backend.py
```
