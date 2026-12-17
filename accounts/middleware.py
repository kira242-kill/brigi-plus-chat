
# ==========================================================
# MIDDLEWARE PERSONNALISÉ DES ERREURS HTTP ET DE PRÉSENCE
# Projet : Brigi + Chat
# ==========================================================

from django.shortcuts import render
from django.utils import timezone

from .models import ActivitySession


class PresenceTrackingMiddleware:
    """
    Actualise l'activité de l'utilisateur connecté.

    - Une session est considérée comme inactive après 30 minutes.
    - Le champ last_seen est actualisé au maximum toutes les 30 secondes.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):

        # Les routes de présence gèrent elles-mêmes leur activité.
        # Leur consultation ne doit pas renouveler artificiellement last_seen.
        if request.path.startswith('/presence/'):
            return self.get_response(request)

        if request.user.is_authenticated and request.user.is_active:

            now = timezone.now()

            session = ActivitySession.objects.filter(
                user=request.user,
                ended_at__isnull=True
            ).order_by('-started_at').first()

            if session is None:

                ActivitySession.objects.create(
                    user=request.user,
                    started_at=now,
                    last_seen=now
                )

            elif (now - session.last_seen).total_seconds() > 30 * 60:

                session.ended_at = session.last_seen
                session.save(update_fields=['ended_at'])

                ActivitySession.objects.create(
                    user=request.user,
                    started_at=now,
                    last_seen=now
                )

            elif (now - session.last_seen).total_seconds() >= 30:

                session.last_seen = now
                session.save(update_fields=['last_seen'])

        response = self.get_response(request)

        return response


class CustomHTTPErrorMiddleware:

    # Correspondance entre les codes HTTP et leurs templates.
    ERROR_TEMPLATES = {
        403: 'errors/403.html',
        405: 'errors/405.html',
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):

        response = self.get_response(request)

        template_name = self.ERROR_TEMPLATES.get(
            response.status_code
        )

        if template_name:

            allowed_methods = response.get('Allow')

            response = render(
                request,
                template_name,
                status=response.status_code
            )

            if allowed_methods:
                response['Allow'] = allowed_methods

        return response
