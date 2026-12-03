from django.urls import path, include


from accounts import views as accounts_views


urlpatterns = [

    # Page d'accueil publique de Brigi + Chat.
    path('', accounts_views.home_view, name='accueil'),

    # Chargement des routes de l'application.
    # Les routes administratives sont également définies dans accounts/urls.py.
    path('accounts/', include('accounts.urls')),
]


# ==========================================================
# GESTIONNAIRES GLOBAUX DES ERREURS HTTP
# ==========================================================
# Ces gestionnaires indiquent à Django quelles fonctions
# utiliser lorsqu'une erreur HTTP correspondante survient.
# ==========================================================

# Erreur 400 : requête incorrecte.
handler400 = 'accounts.error_views.bad_request'

# Erreur 403 : accès interdit.
handler403 = 'accounts.error_views.permission_denied'

# Erreur 404 : page introuvable.
handler404 = 'accounts.error_views.page_not_found'

# Erreur 500 : erreur interne du serveur.
handler500 = 'accounts.error_views.server_error'