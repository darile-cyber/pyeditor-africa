"""
Vues de l'éditeur de code
"""
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.http import JsonResponse
from django.contrib import messages
from django.conf import settings
from django.utils import timezone
import json, logging

from .models import Snippet, Execution, DailyUsage, Challenge, ChallengeSubmission
from sandbox.runner import get_sandbox

logger = logging.getLogger(__name__)


# ── Éditeur principal ─────────────────────────────────────────────────────────

def editor(request, snippet_id=None):
    """Page principale de l'éditeur."""
    snippet = None

    if snippet_id:
        snippet = get_object_or_404(Snippet, id=snippet_id)
        # Incrémenter les vues si ce n'est pas le propriétaire
        if snippet.user != request.user:
            Snippet.objects.filter(pk=snippet.pk).update(
                views_count=snippet.views_count + 1
            )
    else:
        # Dernier snippet de l'utilisateur
        if request.user.is_authenticated:
            snippet = Snippet.objects.filter(user=request.user).first()

    # Snippet par défaut
    default_code = {
        "python": '# Bienvenue dans PyEditor Africa !\n\nname = input("Quel est votre prénom ? ")\nprint(f"Bonjour {name}, bon coding ! 🚀")\n\n# Calculer la somme des 10 premiers nombres\ntotal = sum(range(1, 11))\nprint(f"Somme 1 à 10 = {total}")',
        "javascript": 'console.log("Hello, Africa! 🌍");\n\n// Calcul fibonacci\nfunction fib(n) {\n  if (n <= 1) return n;\n  return fib(n-1) + fib(n-2);\n}\n\nfor (let i = 0; i <= 10; i++) {\n  console.log(`fib(${i}) = ${fib(i)}`);\n}',
        "bash": '#!/bin/bash\necho "Hello depuis Bash ! 🐚"\n\n# Lister les fichiers\nls -la /tmp\n\n# Variable et boucle\nfor i in 1 2 3 4 5; do\n  echo "Compteur : $i"\ndone',
        "c": '#include <stdio.h>\n\nint main() {\n    printf("Hello, Africa! \\n");\n    \n    int sum = 0;\n    for (int i = 1; i <= 10; i++) {\n        sum += i;\n    }\n    printf("Somme 1 à 10 = %d\\n", sum);\n    \n    return 0;\n}',
    }

    # Historique d'exécutions récentes
    recent_execs = []
    if request.user.is_authenticated:
        recent_execs = Execution.objects.filter(
            user=request.user
        ).order_by("-created_at")[:5]

    # Stats du jour
    today_count = 0
    if request.user.is_authenticated:
        from django.db.models import Sum
        usage = DailyUsage.objects.filter(
            user=request.user, date=timezone.now().date()
        ).first()
        today_count = usage.count if usage else 0

    return render(request, "editor/editor.html", {
        "snippet":        snippet,
        "default_code":   json.dumps(default_code),
        "languages":      settings.SUPPORTED_LANGUAGES,
        "today_count":    today_count,
        "daily_limit":    settings.FREE_EXECUTIONS_PER_DAY,
        "recent_execs":   recent_execs,
        "sandbox_enabled": settings.SANDBOX_ENABLED,
    })


# ── API d'exécution ───────────────────────────────────────────────────────────

@require_POST
def execute(request):
    """
    API POST — exécute le code et retourne le résultat JSON.
    C'est l'endpoint le plus critique : rate limiting + sandbox.
    """
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "JSON invalide"}, status=400)

    code     = data.get("code", "").strip()
    language = data.get("language", "python")
    stdin    = data.get("stdin", "")

    # Validations
    if not code:
        return JsonResponse({"error": "Le code ne peut pas être vide"}, status=400)

    if language not in settings.SUPPORTED_LANGUAGES:
        return JsonResponse({"error": f"Langage non supporté : {language}"}, status=400)

    if len(code) > 100_000:
        return JsonResponse({"error": "Code trop long (max 100 000 caractères)"}, status=400)

    # Rate limiting
    ip = request.META.get("REMOTE_ADDR")
    allowed = DailyUsage.check_and_increment(
        user=request.user if request.user.is_authenticated else None,
        ip=ip,
        limit=settings.FREE_EXECUTIONS_PER_DAY,
    )
    if not allowed:
        return JsonResponse({
            "error": f"Limite journalière atteinte ({settings.FREE_EXECUTIONS_PER_DAY} exécutions/jour). Revenez demain !",
            "rate_limited": True,
        }, status=429)

    # Créer l'enregistrement d'exécution
    exec_obj = Execution.objects.create(
        user=request.user if request.user.is_authenticated else None,
        language=language,
        code=code,
        stdin=stdin,
        status="running",
        ip_address=ip,
        started_at=timezone.now(),
    )

    # Exécution dans la sandbox
    try:
        SandboxClass = get_sandbox()
        result       = SandboxClass.run_safe(code, language, stdin)

        # Mettre à jour l'exécution
        exec_obj.stdout      = result.stdout
        exec_obj.stderr      = result.stderr
        exec_obj.exit_code   = result.exit_code
        exec_obj.status      = result.status
        exec_obj.duration_ms = result.duration_ms
        exec_obj.finished_at = timezone.now()
        exec_obj.save()

        return JsonResponse({
            "execution_id": str(exec_obj.id),
            "stdout":      result.stdout,
            "stderr":      result.stderr,
            "exit_code":   result.exit_code,
            "status":      result.status,
            "duration_ms": result.duration_ms,
        })

    except Exception as e:
        logger.exception("Execution error")
        exec_obj.status = "error"
        exec_obj.stderr = str(e)
        exec_obj.save()
        return JsonResponse({"error": "Erreur interne du serveur"}, status=500)


# ── Snippets ──────────────────────────────────────────────────────────────────

@require_POST
def save_snippet(request):
    """Sauvegarde ou met à jour un snippet."""
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "JSON invalide"}, status=400)

    snippet_id = data.get("snippet_id")
    code       = data.get("code", "")
    language   = data.get("language", "python")
    title      = data.get("title", "Sans titre")[:200]
    is_public  = data.get("is_public", False)

    user = request.user if request.user.is_authenticated else None

    if snippet_id:
        try:
            snippet = Snippet.objects.get(id=snippet_id, user=user)
            snippet.code      = code
            snippet.language  = language
            snippet.title     = title
            snippet.is_public = is_public
            snippet.save()
        except Snippet.DoesNotExist:
            snippet = None
    else:
        snippet = None

    if not snippet:
        snippet = Snippet.objects.create(
            user=user, code=code, language=language,
            title=title, is_public=is_public,
        )

    return JsonResponse({
        "snippet_id": str(snippet.id),
        "share_url":  f"/editor/{snippet.id}/",
        "saved":      True,
    })


@login_required
def my_snippets(request):
    """Liste des snippets de l'utilisateur."""
    snippets = Snippet.objects.filter(user=request.user).order_by("-updated_at")
    return render(request, "editor/snippets.html", {"snippets": snippets})


def public_snippets(request):
    """Snippets publics — galerie communautaire."""
    snippets = Snippet.objects.filter(is_public=True).select_related("user") \
                              .order_by("-created_at")
    lang_filter = request.GET.get("lang", "")
    if lang_filter:
        snippets = snippets.filter(language=lang_filter)
    return render(request, "editor/public.html", {
        "snippets":    snippets,
        "languages":   settings.SUPPORTED_LANGUAGES,
        "lang_filter": lang_filter,
    })


def fork_snippet(request, snippet_id):
    """Fork d'un snippet public."""
    original = get_object_or_404(Snippet, id=snippet_id, is_public=True)
    user     = request.user if request.user.is_authenticated else None

    fork = Snippet.objects.create(
        user=user,
        title=f"Fork de {original.title}",
        language=original.language,
        code=original.code,
        forked_from=original,
        is_public=False,
    )
    Snippet.objects.filter(pk=original.pk).update(forks_count=original.forks_count + 1)
    return redirect("editor_snippet", snippet_id=str(fork.id))


# ── Challenges ────────────────────────────────────────────────────────────────

def challenge_list(request):
    """Liste des challenges de code."""
    challenges = Challenge.objects.filter(is_active=True)
    solved_ids = set()
    if request.user.is_authenticated:
        solved_ids = set(
            ChallengeSubmission.objects.filter(
                user=request.user, passed=True
            ).values_list("challenge_id", flat=True)
        )
    return render(request, "editor/challenges.html", {
        "challenges": challenges,
        "solved_ids": solved_ids,
    })


def challenge_detail(request, slug):
    """Challenge individuel avec éditeur."""
    challenge = get_object_or_404(Challenge, slug=slug, is_active=True)
    best_sub  = None
    if request.user.is_authenticated:
        best_sub = ChallengeSubmission.objects.filter(
            user=request.user, challenge=challenge
        ).order_by("-passed", "-submitted_at").first()

    return render(request, "editor/challenge_detail.html", {
        "challenge": challenge,
        "best_sub":  best_sub,
        "languages": settings.SUPPORTED_LANGUAGES,
    })


@require_POST
def submit_challenge(request, slug):
    """Soumet une solution à un challenge et exécute les tests."""
    challenge = get_object_or_404(Challenge, slug=slug, is_active=True)

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "JSON invalide"}, status=400)

    user_code = data.get("code", "").strip()
    if not user_code:
        return JsonResponse({"error": "Code vide"}, status=400)

    # Injecter le code utilisateur + les tests
    combined_code = f"{user_code}\n\n# --- Tests automatiques ---\n{challenge.test_code}"

    SandboxClass = get_sandbox()
    result       = SandboxClass.run_safe(combined_code, challenge.language)

    # Déterminer si les tests passent
    passed      = result.exit_code == 0 and result.status == "success"
    test_output = result.stdout + ("\n" + result.stderr if result.stderr else "")

    sub = ChallengeSubmission.objects.create(
        user=request.user if request.user.is_authenticated else None,
        challenge=challenge,
        code=user_code,
        passed=passed,
        test_output=test_output,
    )

    return JsonResponse({
        "passed":      passed,
        "test_output": test_output,
        "status":      result.status,
        "duration_ms": result.duration_ms,
    })


# ── Historique ────────────────────────────────────────────────────────────────

@login_required
def history(request):
    """Historique des exécutions de l'utilisateur."""
    execs = Execution.objects.filter(user=request.user).order_by("-created_at")[:50]
    return render(request, "editor/history.html", {"executions": execs})
