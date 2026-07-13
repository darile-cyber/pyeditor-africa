"""
WebSocket Consumer — Streaming de l'output en temps réel
Permet d'afficher la sortie du code au fur et à mesure
au lieu d'attendre la fin de l'exécution.
"""
import json
import asyncio
import threading
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.conf import settings


class ExecutionConsumer(AsyncWebsocketConsumer):
    """Consumer WebSocket pour l'exécution de code en streaming."""

    async def connect(self):
        self.user = self.scope.get("user")
        await self.accept()
        await self.send(json.dumps({
            "type": "connected",
            "message": "Connexion WebSocket établie"
        }))

    async def disconnect(self, close_code):
        pass

    async def receive(self, text_data):
        """Reçoit le code à exécuter et lance l'exécution."""
        try:
            data     = json.loads(text_data)
            code     = data.get("code", "").strip()
            language = data.get("language", "python")
            stdin    = data.get("stdin", "")
        except (json.JSONDecodeError, KeyError):
            await self.send_error("Format de message invalide")
            return

        if not code:
            await self.send_error("Le code est vide")
            return

        if language not in settings.SUPPORTED_LANGUAGES:
            await self.send_error(f"Langage non supporté : {language}")
            return

        # Notifier le début
        await self.send(json.dumps({
            "type":    "execution_start",
            "message": f"Exécution {language} démarrée…",
            "language": language,
        }))

        # Exécuter dans un thread séparé pour ne pas bloquer l'event loop
        result = await asyncio.get_event_loop().run_in_executor(
            None,
            self._run_sandbox,
            code, language, stdin
        )

        # Envoyer le résultat complet
        await self.send(json.dumps({
            "type":        "execution_result",
            "stdout":      result["stdout"],
            "stderr":      result["stderr"],
            "exit_code":   result["exit_code"],
            "status":      result["status"],
            "duration_ms": result["duration_ms"],
        }))

    def _run_sandbox(self, code: str, language: str, stdin: str) -> dict:
        """Exécution synchrone dans un thread (appelée via run_in_executor)."""
        from sandbox.runner import get_sandbox
        SandboxClass = get_sandbox()
        result       = SandboxClass.run_safe(code, language, stdin)
        return result.to_dict()

    async def send_error(self, message: str):
        await self.send(json.dumps({
            "type":    "error",
            "message": message,
        }))
