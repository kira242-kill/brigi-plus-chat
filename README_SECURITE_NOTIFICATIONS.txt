BRIGI + CHAT — CORRECTIF DE SÉCURITÉ DES NOTIFICATIONS

Pourquoi ce correctif ?
L'ouverture d'une notification change son état (is_read). Cette modification ne doit
pas être déclenchée par une requête GET. Le cahier des charges de Brigi + Chat
exige qu'aucune modification de données ne soit effectuée par GET.

Ce correctif :
- remplace @require_GET par @require_POST sur open_notification ;
- lit le numéro de page depuis request.POST ;
- remplace les liens d'ouverture par des formulaires POST avec {% csrf_token %} ;
- conserve les libellés, les destinations, les invitations et la pagination ;
- ajoute un style de bouton ressemblant à un lien.

Installation : extraire à la racine du projet, en conservant l'arborescence,
et accepter le remplacement des trois fichiers contenus dans l'archive.

Puis exécuter :
  python -m py_compile accounts\views.py
  python manage.py check
  python manage.py shell -c "from django.template.loader import get_template; get_template('accounts/notifications.html'); print('Template notifications valide.')"

Test de sécurité attendu : GET sur open_notification = HTTP 405 et la notification
reste non lue ; POST avec CSRF valide = la notification concernée devient lue.
Aucune migration n'est nécessaire. Ne pas déployer avant les tests.
