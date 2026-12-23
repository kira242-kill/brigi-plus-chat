# Brigi + Chat

**Brigi + Chat** est une plateforme communautaire développée avec Django. Elle permet aux utilisateurs de publier des contenus, d'échanger des messages et d'interagir au sein d'un réseau social.

## 1. Technologies utilisées

- Python
- Django
- HTML, CSS et JavaScript
- SQLite en développement local
- PostgreSQL en production
- Cloudinary pour le stockage des médias
- WhiteNoise pour les fichiers statiques
- Gunicorn pour le serveur de production

Les dépendances Python sont répertoriées dans `requirements.txt`.

## 2. Fonctionnalités principales

### Publications et fil d'actualité
- Publications textuelles, images et vidéos.
- Galeries de quatre images maximum par publication.
- Limite de 2 000 caractères par publication.
- Gestion de la visibilité des publications.
- Likes, commentaires, réponses et partages.
- Abonnements et préférences du fil d'actualité.

### Profils et interactions
- Profils publics et privés.
- Gestion des informations personnelles et de leur visibilité.
- Publications, photos et statuts.
- Demandes d'amitié et abonnements.

### Messagerie
- Conversations privées et groupes.
- Messages éphémères avec plusieurs déclencheurs et durées.
- Accusés de lecture.
- Gestion de l'expiration et du nettoyage des messages.

### Notifications
- Notifications liées aux interactions.
- Ouverture sécurisée par requête POST.
- Protection CSRF.

### Administration
- Interface d'administration personnalisée.
- Gestion des utilisateurs et des publications.
- Modération des commentaires et signalements.
- Journalisation des actions administratives.
- Paramètres généraux du site.
- Exportation de données administratives.

## 3. Prérequis

- Python compatible avec la version de Django utilisée.
- Git.
- Un environnement virtuel Python.
- Un compte Cloudinary pour le stockage des médias.
- Une base PostgreSQL pour le déploiement en production.

## 4. Installation locale sous Windows

Ouvrir CMD dans le dossier contenant `manage.py`.

Activer l'environnement virtuel :

```cmd
..\mv\Scripts\activate
```

Installer les dépendances :

```cmd
pip install -r requirements.txt
```

Créer le fichier de configuration local à partir du modèle :

```cmd
copy .env.example .env
```

Modifier ensuite `.env` avec les paramètres adaptés à l'environnement local.

Pour le développement local, utiliser notamment :

```dotenv
DEBUG=True
DATABASE_URL=
```

La clé `SECRET_KEY` doit être remplacée par une véritable clé secrète.

## 5. Variables d'environnement

Le fichier `.env.example` présente les variables nécessaires :

| Variable | Utilisation |
|---|---|
| SECRET_KEY | Clé secrète Django |
| DEBUG | Mode développement |
| ALLOWED_HOSTS | Hôtes autorisés |
| CSRF_TRUSTED_ORIGINS | Origines CSRF autorisées |
| DATABASE_URL | Connexion à la base de données |
| CLOUDINARY_CLOUD_NAME | Nom du compte Cloudinary |
| CLOUDINARY_API_KEY | Identifiant API Cloudinary |
| CLOUDINARY_API_SECRET | Secret API Cloudinary |
| EMAIL_BACKEND | Backend d'envoi des e-mails |
| EMAIL_HOST | Serveur SMTP |
| EMAIL_PORT | Port SMTP |
| EMAIL_HOST_USER | Identifiant SMTP |
| EMAIL_HOST_PASSWORD | Mot de passe SMTP |
| EMAIL_USE_TLS | Activation TLS |
| DEFAULT_FROM_EMAIL | Adresse d'expédition |

**Important :** le fichier `.env` contient des informations confidentielles. Il ne doit jamais être publié sur GitHub.

## 6. Configuration Cloudinary

Les médias sont stockés sur Cloudinary.

Les paramètres suivants doivent être renseignés dans l'environnement :

- `CLOUDINARY_CLOUD_NAME`
- `CLOUDINARY_API_KEY`
- `CLOUDINARY_API_SECRET`

Le projet utilise un stockage personnalisé pour contrôler l'accès aux médias protégés.

Ne jamais publier les identifiants Cloudinary.

## 7. Base de données et migrations

En développement local, SQLite peut être utilisé lorsque `DATABASE_URL` est vide et que `DEBUG=True`.

En production, une URL PostgreSQL doit être fournie dans `DATABASE_URL`.

Pour appliquer les migrations :

```cmd
python manage.py migrate
```

Ne jamais supprimer les migrations existantes pour résoudre un problème de migration.

## 8. Fichiers statiques

Pour préparer les fichiers statiques :

```cmd
python manage.py collectstatic --noinput
```

WhiteNoise est utilisé pour leur distribution en production.

## 9. Récupération du mot de passe

La récupération du mot de passe par e-mail est désactivée par défaut.

Elle peut être activée depuis les paramètres de l'administration lorsque le service de messagerie est correctement configuré.

Tant que cette fonctionnalité n'est pas activée, l'utilisateur voit le message indiquant qu'elle est en développement.

## 10. Sécurité

Le projet applique notamment les principes suivants :

- Protection CSRF des formulaires.
- Contrôle des permissions avant les opérations sensibles.
- Utilisation de requêtes POST pour les modifications de données.
- Protection des médias selon les autorisations.
- Conservation des secrets dans les variables d'environnement.
- Journalisation des opérations administratives.
- Configuration sécurisée des cookies et du protocole HTTPS en production.

## 11. Déploiement sur Render

Le dépôt GitHub est utilisé comme source du déploiement.

Les variables d'environnement doivent être configurées dans Render.

En production :

- `DEBUG=False`
- `SECRET_KEY` doit contenir une clé secrète robuste.
- `DATABASE_URL` doit pointer vers PostgreSQL.
- Les identifiants Cloudinary doivent être renseignés.
- Les domaines autorisés et origines CSRF doivent être configurés.

Le serveur de production utilise Gunicorn.

## 12. Documentation complémentaire

Les documents spécialisés du projet sont conservés à la racine :

- `INSTALLATION.txt`
- `INSTALLATION_MESSAGERIE.txt`
- `README_LOT_2.txt`
- `README_PUBLICATIONS.txt`
- `README_SECURITE_NOTIFICATIONS.txt`

Ils apportent des précisions sur les fonctionnalités et les évolutions du projet.

---

**Projet : Brigi + Chat**
Application communautaire développée avec Django.