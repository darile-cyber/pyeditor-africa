# PyEditor Africa — Éditeur de code en ligne avec sandbox Docker

## Installation rapide

```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# 1. Builder l'image Docker sandbox (IMPORTANT)
docker build -t code-sandbox:latest sandbox/

# 2. Migrations
python manage.py makemigrations editor users
python manage.py migrate
python manage.py loaddata fixtures/challenges.json
python manage.py createsuperuser

# 3. Lancer le serveur ASGI (Daphne pour les WebSockets)
daphne -p 8000 code_editor.asgi:application

# OU en développement sans WebSocket :
python manage.py runserver
```

Ouvrir : http://localhost:8000

## Architecture de sécurité

```
Navigateur → Django View → DockerSandbox.run()
                               ↓
                    docker run --network=none
                               --memory=64m
                               --cpu-quota=50000
                               --pids-limit=64
                               --read-only
                               --cap-drop=ALL
                               --user=nobody
                               --rm
                               code-sandbox:latest
                               ↓
                    Le code s'exécute ici,
                    isolé du système hôte.
                    Tué après 10 secondes.
```

## Mode sans Docker (développement)

Si Docker n'est pas disponible, le système bascule automatiquement
sur un mode fallback qui exécute Python localement (UNIQUEMENT pour dev).

Pour forcer le mode fallback :
```
SANDBOX_ENABLED=False python manage.py runserver
```

## Variables d'environnement

```env
SECRET_KEY=changez-ceci
DEBUG=True
SANDBOX_ENABLED=True
SANDBOX_IMAGE=code-sandbox:latest
SANDBOX_TIMEOUT=10
SANDBOX_MEMORY=64m
FREE_EXECUTIONS_PER_DAY=50
```

## Structure

```
code_editor/
├── code_editor/          ← Config Django + ASGI
├── editor/               ← Vues, modèles, WebSocket consumer
│   ├── models.py         ← Snippet, Execution, Challenge, DailyUsage
│   ├── views.py          ← editor, execute, save, challenges
│   ├── consumers.py      ← WebSocket pour output temps réel
│   ├── routing.py        ← Routes WebSocket
│   └── urls.py
├── sandbox/
│   ├── runner.py         ← DockerSandbox + FallbackSandbox
│   └── Dockerfile        ← Image sandbox sécurisée
├── users/                ← Auth simple
├── templates/
│   ├── base/home.html    ← Landing page
│   ├── editor/editor.html← Éditeur CodeMirror complet
│   └── users/            ← Login, register
└── fixtures/
    └── challenges.json   ← 5 challenges Python prêts
```

## Langages supportés

| Langage    | Runtime      | Libs incluses        |
|------------|-------------|----------------------|
| Python 3.11| python3 -u  | numpy, pandas, requests |
| JavaScript | Node.js     | —                    |
| Bash       | bash        | outils système       |
| C          | gcc → exec  | stdlib               |

## Pricing suggéré

| Plan     | Prix       | Exécutions/jour |
|----------|-----------|-----------------|
| Gratuit  | 0$        | 50              |
| Pro      | 9$/mois   | 500 + snippets privés |
| Équipe   | 29$/mois  | Illimité + challenges perso |
