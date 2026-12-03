# ==========================================================
# MIDDLEWARE PERSONNALISÉ DES ERREURS HTTP
# Projet : Brigi + Chat
# ==========================================================

from django.shortcuts import render


class CustomHTTPErrorMiddleware:

    # Correspondance entre les codes HTTP et leurs templates.
    ERROR_TEMPLATES = {
        403: 'errors/403.html',
        405: 'errors/405.html',
    }

    # Initialisation du middleware.
    def __init__(self, get_response):
        self.get_response = get_response

    # Traitement de chaque requête.
    def __call__(self, request):

        # Laisse Django traiter normalement la requête.
        response = self.get_response(request)

        # Récupère le template correspondant au code HTTP.
        template_name = self.ERROR_TEMPLATES.get(
            response.status_code
        )

        # Personnalise les réponses 403 et 405.
        if template_name:

            # L'en-tête Allow est nécessaire pour une réponse 405.
            allowed_methods = response.get('Allow')

            # Affiche la page d'erreur correspondante.
            response = render(
                request,
                template_name,
                status=response.status_code
            )

            # Conserve les méthodes HTTP autorisées.
            if allowed_methods:
                response['Allow'] = allowed_methods

        # Retourne la réponse au navigateur.
        return response