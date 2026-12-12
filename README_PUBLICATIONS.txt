BRIGI + CHAT — MISE À JOUR DES PUBLICATIONS / GALERIE

PÉRIMÈTRE DE CE LOT
- Limite le texte d'une publication à 2 000 caractères.
- Permet jusqu'à 4 images par publication, avec 8 Mo maximum au total.
- Conserve la publication vidéo existante (une vidéo de 50 Mo maximum), séparément des images.
- Conserve la compatibilité avec les anciennes publications qui utilisent encore Article.image.
- Ajoute ArticleImage pour stocker les nouvelles galeries.
- Ajoute l'option allow_repost et vérifie cette autorisation côté serveur avant d'enregistrer un partage.
- Ajoute l'affichage en grille et l'agrandissement des images.
- Met à jour les vues et les URL d'affichage et de téléchargement des images de galerie.

CE LOT NE TERMINE PAS ENCORE TOUTE LA SECTION 5.3
Les vues de modification/suppression par l'auteur, la pagination du fil par 10 et les onglets Tous/Abonnements sont encore à traiter dans les lots suivants.
Le partage existant enregistre un événement Share ; la republication complète avec copie dans le fil, attribution de l'auteur d'origine et notification reste une fonction Bonus à traiter séparément.
La modification ultérieure des préférences allow_download et allow_repost sera intégrée avec l'écran de modification de publication.

INSTALLATION
1. Faire une sauvegarde du projet.
2. Extraire le ZIP à la racine du projet article_community, en conservant les sous-dossiers accounts/... et en autorisant le remplacement des fichiers.
3. Le ZIP ne contient pas accounts/admin.py et ne rétablit donc pas ce fichier supprimé.
4. Le ZIP ne contient pas accounts/forms.py et ne modifie donc pas son commentaire actuel.

COMMANDES WINDOWS
Depuis CMD :

cd /d "C:\Users\ajc\Desktop\Django_2027\article_community"
call "..\mv\Scripts\activate.bat"
python manage.py makemigrations accounts
python manage.py migrate
python manage.py check
python manage.py makemigrations --check --dry-run

Une nouvelle migration accounts sera générée localement. Ne supprimez aucune ancienne migration et ne réinitialisez pas la base.

CONTRÔLES EFFECTUÉS SUR CE LOT
- Syntaxe Python de models.py, views.py et urls.py analysée.
- Syntaxe JavaScript contrôlée avec node --check.
- Présence des routes, vues et champs de galerie vérifiée statiquement.
- Le contrôle Django manage.py check doit être exécuté dans l'environnement Windows du projet après installation.
