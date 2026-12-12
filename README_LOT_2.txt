BRIGI + CHAT — LOT SUIVANT : VISIBILITÉ, ABONNEMENTS ET GESTION DU FIL

FICHIERS FOURNIS :
- accounts/models.py
- accounts/views.py
- accounts/urls.py
- accounts/templates/accounts/accueil.html
- accounts/templates/accounts/article_details.html
- accounts/templates/accounts/create_article.html
- accounts/templates/accounts/public_profile.html
- accounts/static/accounts/css/style.css

FONCTIONNALITÉS :
1. Visibilité de publication : « Tout le monde » ou « Moi uniquement ».
2. Contrôle de visibilité dans la page détail, les commentaires, les likes,
   le partage, les images, les vidéos et les téléchargements.
3. Modifications/suppressions réservées à l'auteur de la publication.
4. Remplacement ou retrait des médias lors de la modification.
5. Abonnements unilatéraux séparés des demandes d'amitié existantes.
6. Fil « Tous » / « Abonnements » et pagination de dix publications.
7. Abonnement/désabonnement depuis les cartes et les profils publics.

INSTALLATION :
1. Faire une sauvegarde du projet et de la base de données.
2. Extraire le contenu du ZIP à la racine du dossier article_community,
   en respectant les dossiers et sous-dossiers.
3. Dans CMD, depuis :
   C:\Users\ajc\Desktop\Django_2027\article_community
   avec l'environnement (mv) activé, exécuter :

   python manage.py makemigrations accounts
   python manage.py migrate
   python manage.py check
   python manage.py makemigrations --check --dry-run

La migration attendue devrait être 0005, car les migrations 0001 à 0004
ont déjà été appliquées dans l'environnement local. Le nom exact du fichier
peut dépendre de l'état réel des migrations. Ne supprimez et ne réinitialisez
aucune migration ou base de données.

IMPORTANT :
- Ce ZIP ne contient pas les migrations générées : Django doit générer la
  migration à partir du modèle actuellement présent sur votre ordinateur.
- Ne poussez pas encore sur GitHub/Render avant d'avoir partagé les résultats
  des quatre commandes et vérifié le fonctionnement de la migration.
- Les abonnements sont distincts des amitiés gérées par Friendship.
- Une publication privée n'est pas repartageable.
- Une suppression de publication supprime aussi ses fichiers médias associés.
