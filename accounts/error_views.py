# ==========================================================
# GESTIONNAIRES PERSONNALISÉS DES ERREURS HTTP
# Projet : Brigi + Chat
# ==========================================================

from django.shortcuts import render
from django.views.decorators.csrf import requires_csrf_token


# ==========================================================
# ERREUR 400 : REQUÊTE INCORRECTE
# ==========================================================
# Cette fonction est appelée lorsqu'une requête est invalide.
# Elle affiche une page personnalisée sans révéler de détails
# techniques au visiteur.
# ==========================================================

@requires_csrf_token
def bad_request(request, exception):
    return render(
        request,
        'errors/400.html',
        status=400
    )


# ==========================================================
# ERREUR 403 : ACCÈS INTERDIT
# ==========================================================
# Cette fonction est appelée lorsqu'un visiteur n'a pas
# l'autorisation d'accéder à une ressource.
# ==========================================================

@requires_csrf_token
def permission_denied(request, exception):
    return render(
        request,
        'errors/403.html',
        status=403
    )


# ==========================================================
# ERREUR 404 : PAGE INTROUVABLE
# ==========================================================
# Cette fonction est appelée lorsqu'une URL ou une ressource
# demandée n'existe pas.
# ==========================================================

@requires_csrf_token
def page_not_found(request, exception):
    return render(
        request,
        'errors/404.html',
        status=404
    )


# ==========================================================
# ERREUR 500 : ERREUR INTERNE DU SERVEUR
# ==========================================================
# Cette fonction affiche une page générique lorsqu'une
# erreur inattendue survient pendant l'exécution du serveur.
# Les détails techniques ne sont pas transmis au visiteur.
# ==========================================================

@requires_csrf_token
def server_error(request):
    return render(
        request,
        'errors/500.html',
        status=500
    )


# ==========================================================
# ERREUR CSRF : REQUÊTE REFUSÉE
# ==========================================================
# Cette fonction personnalise la page affichée lorsqu'une
# requête est rejetée par la protection CSRF de Django.
#
# Le paramètre reason est réservé aux informations internes.
# Il ne sera pas affiché au visiteur.
# ==========================================================

@requires_csrf_token
def csrf_failure(request, reason=''):
    return render(
        request,
        'errors/403.html',
        status=403
    )