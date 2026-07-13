"""
Sandbox Docker — Exécution sécurisée et isolée du code utilisateur
C'est le cœur du système : chaque exécution tourne dans un container
Docker jetable avec des restrictions strictes.
"""
import docker
import threading
import time
import uuid
import os
import logging
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)

# Commandes d'exécution par langage
LANG_RUNNERS = {
    "python":     ["python3", "-u", "/code/main.py"],
    "javascript": ["node", "/code/main.js"],
    "bash":       ["bash", "/code/main.sh"],
    "c":          ["sh", "-c", "gcc /code/main.c -o /code/main && /code/main"],
}

LANG_EXTENSIONS = {
    "python": "py", "javascript": "js",
    "bash": "sh", "c": "c",
}


class SandboxResult:
    """Résultat d'une exécution sandbox."""
    def __init__(self):
        self.stdout      = ""
        self.stderr      = ""
        self.exit_code   = None
        self.status      = "pending"  # success | error | timeout | killed
        self.duration_ms = None

    def to_dict(self):
        return {
            "stdout":      self.stdout,
            "stderr":      self.stderr,
            "exit_code":   self.exit_code,
            "status":      self.status,
            "duration_ms": self.duration_ms,
        }


class DockerSandbox:
    """
    Exécute du code dans un container Docker isolé.

    Sécurité :
    - Pas d'accès réseau (network=none)
    - Mémoire limitée (64MB par défaut)
    - CPU limité (50% d'un cœur)
    - Système de fichiers en lecture seule sauf /tmp
    - Pas de privileges
    - Timeout strict (10s par défaut)
    - Container détruit après exécution
    """

    def __init__(self):
        self.client  = docker.from_env()
        self.timeout = settings.SANDBOX_TIMEOUT_SECONDS
        self.image   = settings.SANDBOX_IMAGE

    def run(self, code: str, language: str, stdin: str = "") -> SandboxResult:
        """
        Lance l'exécution du code et retourne le résultat.
        Méthode principale — thread-safe.
        """
        result = SandboxResult()
        start  = time.monotonic()

        if language not in LANG_RUNNERS:
            result.status = "error"
            result.stderr = f"Langage non supporté : {language}"
            return result

        # Validation basique avant d'entrer dans Docker
        safety_error = self._basic_safety_check(code, language)
        if safety_error:
            result.status = "error"
            result.stderr = safety_error
            return result

        ext         = LANG_EXTENSIONS[language]
        file_path   = f"/tmp/main.{ext}"
        container   = None

        try:
            container = self.client.containers.run(
                image=self.image,
                command=LANG_RUNNERS[language],
                environment={"PYTHONDONTWRITEBYTECODE": "1"},
                volumes={},
                network_disabled=True,          # Pas d'accès réseau
                mem_limit=settings.SANDBOX_MEMORY_LIMIT,
                cpu_quota=settings.SANDBOX_CPU_QUOTA,
                cpu_period=100000,
                pids_limit=64,                  # Max 64 processus
                read_only=True,                 # FS en lecture seule
                tmpfs={"/tmp": "size=8m,noexec"}, # /tmp writable mais petit
                cap_drop=["ALL"],               # Aucune capability Linux
                security_opt=[
                    "no-new-privileges:true",
                    "seccomp=unconfined",
                ],
                user="nobody",                  # Utilisateur sans droits
                working_dir="/tmp",
                stdin_open=bool(stdin),
                detach=True,
                remove=False,
                labels={"sandbox": "true", "managed": "code-editor"},
                # Injecter le code via une variable d'environnement encodée
                # et le reconstruire dans le container
                entrypoint=self._make_entrypoint(code, language, stdin),
            )

            # Attendre la fin avec timeout
            timed_out = False
            try:
                exit_result = container.wait(timeout=self.timeout)
                exit_code   = exit_result.get("StatusCode", -1)
            except Exception:
                timed_out = True
                exit_code = -1

            if timed_out:
                result.status   = "timeout"
                result.stderr   = f"⏱ Timeout : exécution dépassant {self.timeout}s"
                result.exit_code = -1
            else:
                # Récupérer stdout/stderr
                logs = container.logs(stdout=True, stderr=True, stream=False)
                raw  = logs.decode("utf-8", errors="replace")

                # Limiter la taille de l'output
                max_bytes = settings.SANDBOX_MAX_OUTPUT_BYTES
                if len(raw.encode()) > max_bytes:
                    raw      = raw[:max_bytes]
                    raw     += f"\n\n⚠️  Output tronqué ({max_bytes//1024}KB max)"

                result.stdout    = raw
                result.exit_code = exit_code
                result.status    = "success" if exit_code == 0 else "error"

        except docker.errors.ImageNotFound:
            result.status = "error"
            result.stderr = (
                f"Image Docker '{self.image}' introuvable.\n"
                f"Exécutez : docker build -t {self.image} sandbox/"
            )

        except docker.errors.APIError as e:
            result.status = "error"
            result.stderr = f"Erreur Docker API : {str(e)[:200]}"
            logger.error(f"Docker API error: {e}")

        except Exception as e:
            result.status = "error"
            result.stderr = f"Erreur interne sandbox : {str(e)[:200]}"
            logger.exception("Unexpected sandbox error")

        finally:
            # Toujours détruire le container
            if container:
                try:
                    container.kill()
                except Exception:
                    pass
                try:
                    container.remove(force=True)
                except Exception:
                    pass

        result.duration_ms = int((time.monotonic() - start) * 1000)
        return result

    def _make_entrypoint(self, code: str, language: str, stdin: str) -> list:
        """
        Crée un entrypoint shell qui écrit le code dans un fichier
        et l'exécute — sans passer par un volume Docker.
        """
        import base64
        ext         = LANG_EXTENSIONS[language]
        code_b64    = base64.b64encode(code.encode()).decode()
        stdin_b64   = base64.b64encode(stdin.encode()).decode() if stdin else ""

        runner = " ".join(LANG_RUNNERS[language])

        if stdin:
            script = (
                f"echo '{code_b64}' | base64 -d > /tmp/main.{ext} && "
                f"echo '{stdin_b64}' | base64 -d | {runner}"
            )
        else:
            script = (
                f"echo '{code_b64}' | base64 -d > /tmp/main.{ext} && "
                f"{runner}"
            )

        return ["sh", "-c", script]

    def _basic_safety_check(self, code: str, language: str) -> str | None:
        """
        Vérification basique avant d'envoyer en sandbox.
        La sandbox fait le vrai isolement — ceci est juste une
        première ligne de défense pour les cas évidents.
        """
        if len(code) > 100_000:
            return "Code trop long (max 100 000 caractères)"

        if language == "python":
            BLOCKED = [
                "__import__('os').system",
                "subprocess.call",
                "subprocess.run",
                "subprocess.Popen",
                "os.system(",
                "eval(compile(",
            ]
            code_lower = code.lower()
            for pattern in BLOCKED:
                if pattern.lower() in code_lower:
                    return f"Pattern dangereux détecté : {pattern}"

        return None

    @classmethod
    def run_safe(cls, code: str, language: str, stdin: str = "") -> SandboxResult:
        """Factory method — crée une sandbox, exécute, retourne le résultat."""
        sandbox = cls()
        return sandbox.run(code, language, stdin)


# ── Fallback sans Docker (mode développement) ─────────────────────────────────

class FallbackSandbox:
    """
    Exécution locale SANS Docker — uniquement pour le développement.
    NE PAS utiliser en production.
    """

    TIMEOUT = 5

    def run(self, code: str, language: str, stdin: str = "") -> SandboxResult:
        import subprocess, sys, tempfile, os

        result   = SandboxResult()
        start    = time.monotonic()

        if language != "python":
            result.status = "error"
            result.stderr = "Mode fallback : seul Python est supporté sans Docker"
            return result

        with tempfile.NamedTemporaryFile(mode="w", suffix=".py",
                                         delete=False) as f:
            f.write(code)
            tmp_path = f.name

        try:
            proc = subprocess.run(
                [sys.executable, "-u", tmp_path],
                input=stdin.encode() if stdin else b"",
                capture_output=True,
                timeout=self.TIMEOUT,
            )
            result.stdout    = proc.stdout.decode("utf-8", errors="replace")
            result.stderr    = proc.stderr.decode("utf-8", errors="replace")
            result.exit_code = proc.returncode
            result.status    = "success" if proc.returncode == 0 else "error"

        except subprocess.TimeoutExpired:
            result.status = "timeout"
            result.stderr = f"⏱ Timeout : {self.TIMEOUT}s dépassées"

        except Exception as e:
            result.status = "error"
            result.stderr = str(e)

        finally:
            os.unlink(tmp_path)

        result.duration_ms = int((time.monotonic() - start) * 1000)
        return result

    @classmethod
    def run_safe(cls, code, language, stdin=""):
        return cls().run(code, language, stdin)


def get_sandbox():
    """Retourne la sandbox appropriée selon la configuration."""
    if settings.SANDBOX_ENABLED:
        try:
            client = docker.from_env()
            client.ping()
            return DockerSandbox
        except Exception:
            logger.warning("Docker non disponible — fallback sandbox activé")
    return FallbackSandbox
