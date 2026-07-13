# Sandbox Docker — Image sécurisée pour l'exécution de code utilisateur
# Builder : docker build -t code-sandbox:latest .

FROM python:3.11-slim

# Installer Node.js et GCC pour JS et C
RUN apt-get update && apt-get install -y \
    nodejs \
    gcc \
    bash \
    --no-install-recommends && \
    rm -rf /var/lib/apt/lists/*

# Créer un utilisateur sans droits
RUN useradd -m -u 1000 -s /bin/sh sandbox

# Installer les libs Python utiles pour les étudiants
RUN pip install --no-cache-dir \
    requests==2.31.0 \
    numpy==1.26.4 \
    pandas==2.2.0

# Répertoire de travail en lecture seule
WORKDIR /tmp

# Pas de réseau, pas de root, pas de shell interactif
# Ces restrictions sont appliquées par Docker run, pas ici

USER sandbox

# Pas de CMD — l'entrypoint est défini par la sandbox Python
