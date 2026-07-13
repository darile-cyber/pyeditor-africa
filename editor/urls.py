# editor/urls.py
from django.urls import path
from . import views

urlpatterns = [
    path("",                              views.editor,          name="editor"),
    path("<uuid:snippet_id>/",            views.editor,          name="editor_snippet"),
    path("execute/",                      views.execute,         name="execute"),
    path("save/",                         views.save_snippet,    name="save_snippet"),
    path("snippets/",                     views.my_snippets,     name="my_snippets"),
    path("public/",                       views.public_snippets, name="public_snippets"),
    path("fork/<uuid:snippet_id>/",       views.fork_snippet,    name="fork_snippet"),
    path("history/",                      views.history,         name="history"),
    path("challenges/",                   views.challenge_list,  name="challenge_list"),
    path("challenges/<slug:slug>/",       views.challenge_detail,name="challenge_detail"),
    path("challenges/<slug:slug>/submit/",views.submit_challenge,name="submit_challenge"),
]
