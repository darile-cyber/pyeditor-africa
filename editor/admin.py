from django.contrib import admin
from .models import Snippet, Execution, Challenge, ChallengeSubmission, DailyUsage

@admin.register(Challenge)
class ChallengeAdmin(admin.ModelAdmin):
    list_display  = ["title", "difficulty", "points", "language", "is_active", "order"]
    list_editable = ["order", "is_active"]
    list_filter   = ["difficulty", "language"]
    prepopulated_fields = {"slug": ["title"]}

@admin.register(Snippet)
class SnippetAdmin(admin.ModelAdmin):
    list_display = ["title", "language", "user", "is_public", "views_count", "created_at"]
    list_filter  = ["language", "is_public"]

@admin.register(Execution)
class ExecutionAdmin(admin.ModelAdmin):
    list_display = ["id", "language", "status", "duration_ms", "user", "created_at"]
    list_filter  = ["status", "language"]
    readonly_fields = ["code", "stdout", "stderr"]

@admin.register(ChallengeSubmission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ["user", "challenge", "passed", "submitted_at"]
    list_filter  = ["passed"]

admin.site.register(DailyUsage)
