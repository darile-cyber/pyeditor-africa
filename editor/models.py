"""
Modèles de l'éditeur de code
"""
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
import uuid


class Snippet(models.Model):
    """Bout de code sauvegardé par un utilisateur."""
    LANGUAGES = [
        ("python",     "Python"),
        ("javascript", "JavaScript"),
        ("bash",       "Bash"),
        ("c",          "C"),
    ]

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user        = models.ForeignKey(User, on_delete=models.CASCADE,
                                    null=True, blank=True, related_name="snippets")
    title       = models.CharField(max_length=200, default="Sans titre")
    language    = models.CharField(max_length=20, choices=LANGUAGES, default="python")
    code        = models.TextField(default="# Écrivez votre code ici\nprint('Hello, Africa!')")
    is_public   = models.BooleanField(default=False)
    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)
    views_count = models.IntegerField(default=0)
    forks_count = models.IntegerField(default=0)
    forked_from = models.ForeignKey("self", null=True, blank=True,
                                    on_delete=models.SET_NULL, related_name="forks")

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        owner = self.user.username if self.user else "anonyme"
        return f"{self.title} ({self.language}) — {owner}"

    @property
    def short_id(self):
        return str(self.id)[:8]


class Execution(models.Model):
    """Trace de chaque exécution de code."""
    STATUS = [
        ("pending",  "En attente"),
        ("running",  "En cours"),
        ("success",  "Succès"),
        ("error",    "Erreur"),
        ("timeout",  "Timeout"),
        ("killed",   "Tué"),
    ]

    id          = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user        = models.ForeignKey(User, on_delete=models.CASCADE,
                                    null=True, blank=True, related_name="executions")
    snippet     = models.ForeignKey(Snippet, on_delete=models.SET_NULL,
                                    null=True, blank=True, related_name="executions")
    language    = models.CharField(max_length=20, default="python")
    code        = models.TextField()
    stdin       = models.TextField(blank=True, help_text="Entrée standard (input)")

    # Résultat
    status      = models.CharField(max_length=20, choices=STATUS, default="pending")
    stdout      = models.TextField(blank=True)
    stderr      = models.TextField(blank=True)
    exit_code   = models.IntegerField(null=True, blank=True)
    duration_ms = models.IntegerField(null=True, blank=True)

    # Meta
    ip_address  = models.GenericIPAddressField(null=True, blank=True)
    created_at  = models.DateTimeField(auto_now_add=True)
    started_at  = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.language} — {self.status} — {self.created_at:%H:%M:%S}"

    @property
    def duration_display(self):
        if self.duration_ms is None:
            return "—"
        if self.duration_ms < 1000:
            return f"{self.duration_ms}ms"
        return f"{self.duration_ms/1000:.2f}s"


class DailyUsage(models.Model):
    """Compteur d'exécutions par utilisateur par jour (rate limiting)."""
    user        = models.ForeignKey(User, on_delete=models.CASCADE,
                                    null=True, blank=True)
    ip_address  = models.GenericIPAddressField(null=True, blank=True)
    date        = models.DateField(default=timezone.now)
    count       = models.IntegerField(default=0)

    class Meta:
        unique_together = [["user", "date"], ["ip_address", "date"]]

    @classmethod
    def check_and_increment(cls, user=None, ip=None, limit=50) -> bool:
        """Vérifie la limite et incrémente. Retourne True si autorisé."""
        today = timezone.now().date()
        if user and user.is_authenticated:
            obj, _ = cls.objects.get_or_create(user=user, date=today,
                                                defaults={"count": 0})
        else:
            obj, _ = cls.objects.get_or_create(ip_address=ip, date=today,
                                                defaults={"count": 0})
        if obj.count >= limit:
            return False
        obj.count += 1
        obj.save()
        return True


class Challenge(models.Model):
    """Exercice de code avec tests automatiques."""
    DIFFICULTY = [
        ("debutant",      "Débutant"),
        ("intermediaire", "Intermédiaire"),
        ("avance",        "Avancé"),
    ]

    title       = models.CharField(max_length=200)
    slug        = models.SlugField(unique=True)
    description = models.TextField()
    language    = models.CharField(max_length=20, default="python")
    difficulty  = models.CharField(max_length=20, choices=DIFFICULTY, default="debutant")
    points      = models.IntegerField(default=10)
    starter_code = models.TextField(help_text="Code de départ fourni à l'apprenant")
    solution    = models.TextField(help_text="Solution de référence (non visible)")
    test_code   = models.TextField(help_text="Tests automatiques à exécuter")
    order       = models.IntegerField(default=0)
    is_active   = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "difficulty"]

    def __str__(self):
        return f"[{self.difficulty}] {self.title}"


class ChallengeSubmission(models.Model):
    """Soumission d'un challenge par un utilisateur."""
    user        = models.ForeignKey(User, on_delete=models.CASCADE)
    challenge   = models.ForeignKey(Challenge, on_delete=models.CASCADE)
    code        = models.TextField()
    passed      = models.BooleanField(default=False)
    test_output = models.TextField(blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-submitted_at"]
