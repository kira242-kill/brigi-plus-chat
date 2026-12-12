BRIGI + CHAT — TESTS CIBLÉS NOTIFICATIONS ET STATUTS

1. Extraire accounts/test_notifications_statuses.py dans le dossier accounts
   de ton projet. Ne remplace aucun fichier existant.

2. Depuis la racine du projet, avec l'environnement virtuel activé :
   python -m py_compile accounts\test_notifications_statuses.py
   python manage.py test accounts.test_notifications_statuses

Ce module ajoute des tests sans modifier les modèles, les migrations, ni la base
 de données habituelle. Django crée une base de test isolée automatiquement.
