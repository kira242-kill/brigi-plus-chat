
from datetime import timedelta

from django.db import models
from django.conf import settings
from django.utils import timezone
import mimetypes
import uuid

from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxLengthValidator

# ==========================================================
# MODELE DE BASE : IDENTIFIANTS UUID
# ==========================================================

class UUIDModel(models.Model):

    # Chaque modèle qui hérite de cette classe
    # possède automatiquement un identifiant UUID.
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    class Meta:
        abstract = True


# ==========================================================
# MODELE UTILISATEUR PERSONNALISE DE BRIGI + CHAT
# ==========================================================

class User(AbstractUser):

    # Identifiant unique au format UUID.
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )


# ==========================================================
# FONCTION : CALCULER L'EXPIRATION D'UN STATUT APRÈS 24 HEURES
# ==========================================================

def status_expiration():
    # Ajoute exactement 24 heures à la date et à l'heure actuelles.
    return timezone.now() + timedelta(hours=24)


# ==========================================================
# PROFIL UTILISATEUR
# ==========================================================

class Profile(UUIDModel):

    # Chaque utilisateur possède un seul profil.
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile'
    )

    # Photo de profil.
    photo = models.ImageField(
        upload_to='profiles/',
        blank=True,
        null=True
    )

     # Autorisation donnée aux autres utilisateurs de télécharger
    # officiellement la photo de profil.
    # Désactivée par défaut pour protéger les nouveaux profils.
    allow_photo_download = models.BooleanField(default=False)


    # Biographie personnelle.
    bio = models.TextField(max_length=500, blank=True)

    # Informations complémentaires facultatives du profil.
    city = models.CharField(max_length=200, blank=True, default='')
    job = models.CharField(max_length=200, blank=True, default='')
    interests = models.CharField(max_length=200, blank=True, default='')
    external_link = models.URLField(max_length=200, blank=True, default='')

    # Visibilité indépendante de chaque information sur le profil public.
    # Les nouveaux profils affichent ces informations par défaut,
    # mais chaque utilisateur peut désactiver chaque élément séparément.
    show_bio = models.BooleanField(default=True)
    show_city = models.BooleanField(default=True)
    show_job = models.BooleanField(default=True)
    show_interests = models.BooleanField(default=True)
    show_external_link = models.BooleanField(default=True)

    # Contrôle global de la visibilité du profil.
    is_public = models.BooleanField(default=True)

        # ==========================================================
    # THÈMES VISUELS DE BRIGI + CHAT
    # ==========================================================

    THEME_CHOICES = [
        ('glacier', 'Glacier'),
        ('abyss', 'Abyss'),
        ('nebuleuse', 'Nébuleuse'),
        ('pulse', 'Pulse'),
    ]

    theme = models.CharField(
        max_length=10,
        choices=THEME_CHOICES,
        default='glacier'
    )

    # Mode d'affichage indépendant de la palette choisie.
    theme_mode = models.CharField(
        max_length=5,
        choices=[
            ('light', 'Clair'),
            ('dark', 'Sombre'),
        ],
        default='light'
    )

    # Informations utilisées par l'administration pour les suspensions.
    suspended_until = models.DateTimeField(
        null=True,
        blank=True
    )

    suspension_reason = models.TextField(blank=True)

    # Vérifie si le compte est actuellement suspendu.
    @property
    def is_suspended(self):
        return (
            self.suspended_until is not None
            and self.suspended_until > timezone.now()
        )

    # Représentation du profil dans Django.
    def __str__(self):
        return f"Profil de {self.user.username}"


# ==========================================================
# PUBLICATIONS : TEXTES, PHOTOS ET VIDÉOS
# ==========================================================

class Article(UUIDModel):

    # Auteur de la publication.
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='articles'
    )

    # Titre et contenu de la publication.
    title = models.CharField(max_length=200)
    content = models.TextField(max_length=2000)

    # Image facultative.
    image = models.ImageField(
        upload_to='articles/images/',
        blank=True,
        null=True
    )

    # Vidéo facultative.
    video = models.FileField(
        upload_to='articles/videos/',
        blank=True,
        null=True
    )

    # Autorise ou interdit le téléchargement du média.
    allow_download = models.BooleanField(default=True)

    # Autorise ou interdit le repartage de cette publication.
    # Désactivé par défaut pour protéger les publications existantes.
    allow_repost = models.BooleanField(default=False)

    # Visibilité de la publication, indépendante de celle du profil.
    VISIBILITY_CHOICES = [
        ('public', 'Tout le monde'),
        ('private', 'Moi uniquement'),
    ]
    visibility = models.CharField(
        max_length=10,
        choices=VISIBILITY_CHOICES,
        default='public'
    )

    # Contrôle la publication.
    is_published = models.BooleanField(default=True)

    # Informations de modération.
    is_blocked = models.BooleanField(default=False)
    block_reason = models.TextField(blank=True)

    # Dates de création et de modification.
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Retourne le nombre de J'aime.
    @property
    def likes_count(self):
        return self.likes.count()

    # Le cœur rouge apparaît à partir de 10 J'aime.
    @property
    def heart_visible(self):
        # Utilise le compteur déjà annoté sur le fil si disponible.
        if hasattr(self, 'total_likes'):
            return self.total_likes >= 10
        return self.likes_count >= 10

    # Retourne le nombre de partages.
    @property
    def shares_count(self):
        return self.shares.count()

    # Représentation de la publication.
    def __str__(self):
        return self.title


class ArticleImage(UUIDModel):

    # Une publication peut posséder jusqu'à quatre images.
    article = models.ForeignKey(
        Article,
        on_delete=models.CASCADE,
        related_name='gallery_images'
    )

    image = models.ImageField(upload_to='articles/images/')

    # Conserve l'ordre choisi lors du téléversement.
    position = models.PositiveSmallIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['position', 'created_at']
        indexes = [
            models.Index(fields=['article', 'position']),
        ]

    def __str__(self):
        return f"Image {self.position + 1} de {self.article.title}"


# ==========================================================
# PRÉFÉRENCES NÉGATIVES SUR LES PUBLICATIONS
# ==========================================================

class ArticleFeedback(UUIDModel):

    FEEDBACK_CHOICES = [
        ('hidden', 'Masquer cette publication'),
        ('not_interested', 'Je ne souhaite pas voir ce contenu'),
    ]

    # Utilisateur qui donne son avis.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='article_feedbacks'
    )

    # Publication concernée.
    article = models.ForeignKey(
        Article,
        on_delete=models.CASCADE,
        related_name='user_feedbacks'
    )

    # Type de retour négatif.
    feedback_type = models.CharField(
        max_length=20,
        choices=FEEDBACK_CHOICES
    )

    # Dates de création et de modification.
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            # Un utilisateur ne peut donner qu'un seul avis
            # sur une même publication.
            models.UniqueConstraint(
                fields=['user', 'article'],
                name='unique_article_feedback'
            ),
        ]

        indexes = [
            models.Index(fields=['user', 'feedback_type']),
            models.Index(fields=['article', 'feedback_type']),
        ]

    def __str__(self):
        return f"{self.user} - {self.article} - {self.feedback_type}"


# ==========================================================
# CONSULTATIONS UNIQUES DES PUBLICATIONS
# ==========================================================

class ArticleView(UUIDModel):

    # Publication consultée.
    article = models.ForeignKey(
        Article,
        on_delete=models.CASCADE,
        related_name='views'
    )

    # Utilisateur connecté ; vide pour un visiteur anonyme.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name='article_views'
    )

    # Session utilisée pour reconnaître un visiteur anonyme.
    session_key = models.CharField(
        max_length=40,
        blank=True,
        null=True
    )

    # Date de la première consultation enregistrée.
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            # Un compte ne compte qu'une fois par publication.
            models.UniqueConstraint(
                fields=['article', 'user'],
                condition=models.Q(user__isnull=False),
                name='unique_article_view_user'
            ),
            # Une session anonyme ne compte qu'une fois par publication.
            models.UniqueConstraint(
                fields=['article', 'session_key'],
                condition=(
                    models.Q(user__isnull=True)
                    & models.Q(session_key__isnull=False)
                ),
                name='unique_article_view_session'
            ),
        ]

    def __str__(self):
        if self.user_id:
            visitor = self.user.username
        else:
            visitor = 'Visiteur anonyme'
        return f"Vue de {self.article.title} par {visitor}"


# ==========================================================
# SUIVI DES CONSULTATIONS ET DU VISIONNAGE DES PUBLICATIONS
# ==========================================================

class ArticleEngagement(UUIDModel):

    EVENT_CHOICES = [
        ('impression', 'Publication affichée à l’écran'),
        ('view', 'Publication réellement consultée'),
        ('video_watch', 'Vidéo visionnée'),
    ]

    # Publication concernée.
    article = models.ForeignKey(
        Article,
        on_delete=models.CASCADE,
        related_name='engagement_events'
    )

    # Utilisateur connecté, si disponible.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='article_engagements',
        null=True,
        blank=True
    )

    # Identifiant de session pour les visiteurs non connectés.
    session_key = models.CharField(
        max_length=40,
        blank=True,
        default=''
    )

    # Type d'événement enregistré.
    event_type = models.CharField(
        max_length=20,
        choices=EVENT_CHOICES
    )

    # Durée réellement visionnée, en secondes.
    watch_seconds = models.PositiveIntegerField(default=0)

    # Position atteinte dans la vidéo, en secondes.
    watch_position_seconds = models.PositiveIntegerField(default=0)

    # Date de l'événement.
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(
                fields=['article', 'event_type', 'created_at'],
                name='article_event_date_idx'
            ),
            models.Index(
                fields=['user', 'event_type', 'created_at'],
                name='user_event_date_idx'
            ),
            models.Index(
                fields=['session_key', 'event_type'],
                name='session_event_idx'
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(user__isnull=False)
                    | ~models.Q(session_key='')
                ),
                name='article_engagement_has_identity'
            )
        ]

    def __str__(self):
        return f"{self.article_id} - {self.event_type}"



# ==========================================================
# PRÉFÉRENCES DU FIL D'ACTUALITÉ
# ==========================================================

class FeedPreference(UUIDModel):

    FEED_MODE_CHOICES = [
        ('personalized', 'Personnalisé'),
        ('recent', 'Plus récents'),
    ]

    # Utilisateur concerné.
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='feed_preference'
    )

    # Mode d'affichage du fil.
    feed_mode = models.CharField(
        max_length=20,
        choices=FEED_MODE_CHOICES,
        default='personalized'
    )

    # Date de création et de dernière modification.
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Préférence du fil d'actualité"
        verbose_name_plural = "Préférences du fil d'actualité"

    def __str__(self):
        return f"Fil de {self.user} : {self.feed_mode}"


# ==========================================================
# HASHTAGS
# ==========================================================

class Hashtag(UUIDModel):

    # Nom normalisé du hashtag, sans le symbole #.
    # Exemple : python, informatique, cisco.
    name = models.CharField(
        max_length=100,
        unique=True
    )

    # Date de création.
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        indexes = [
            models.Index(fields=['name']),
        ]

    def save(self, *args, **kwargs):
        # Évite les doublons liés aux majuscules.
        self.name = self.name.strip().lstrip('#').casefold()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"#{self.name}"


# ==========================================================
# ASSOCIATION ENTRE PUBLICATIONS ET HASHTAGS
# ==========================================================

class ArticleHashtag(UUIDModel):

    # Publication concernée.
    article = models.ForeignKey(
        Article,
        on_delete=models.CASCADE,
        related_name='article_hashtags'
    )

    # Hashtag associé.
    hashtag = models.ForeignKey(
        Hashtag,
        on_delete=models.CASCADE,
        related_name='hashtag_articles'
    )

    # Date d'association.
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # Un même hashtag ne peut être associé deux fois
        # à la même publication.
        constraints = [
            models.UniqueConstraint(
                fields=['article', 'hashtag'],
                name='unique_article_hashtag'
            )
        ]

        indexes = [
            models.Index(fields=['hashtag', 'article']),
        ]

    def __str__(self):
        return f"{self.article_id} - #{self.hashtag.name}"


# ==========================================================
# COMMENTAIRES ET RÉPONSES IMBRIQUÉES
# ==========================================================

class Comment(UUIDModel):

    # Publication concernée.
    article = models.ForeignKey(
        Article,
        on_delete=models.CASCADE,
        related_name='comments'
    )

    # Auteur du commentaire.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='comments'
    )

    # Parent facultatif : permet les réponses sans limite de profondeur.
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name='replies'
    )

    # Texte du commentaire : maximum 1 000 caractères.
    content = models.TextField(
        max_length=1000,
        validators=[MaxLengthValidator(1000)]
    )

    # Date de création.
    created_at = models.DateTimeField(auto_now_add=True)
    # Indique si le commentaire a été supprimé.
    # Permet de conserver les réponses et leur hiérarchie.
    is_deleted = models.BooleanField(default=False)

    class Meta:
        constraints = [
            # Un commentaire ne peut pas être son propre parent.
            models.CheckConstraint(
                condition=(
                    models.Q(parent__isnull=True)
                    | ~models.Q(parent=models.F('id'))
                ),
                name='comment_cannot_be_own_parent'
            ),
        ]

    # Nombre de J'aime sur ce commentaire.
    @property
    def likes_count(self):
        return self.comment_likes.count()

    # Représentation du commentaire.
    def __str__(self):
        return f"Commentaire de {self.user.username}"


# ==========================================================
# J'AIME SUR LES PUBLICATIONS
# ==========================================================

class Like(UUIDModel):

    # Publication aimée.
    article = models.ForeignKey(
        Article,
        on_delete=models.CASCADE,
        related_name='likes'
    )

    # Utilisateur qui aime la publication.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='likes'
    )

    # Date du J'aime.
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # Un utilisateur ne peut aimer qu'une seule fois une publication.
        constraints = [
            models.UniqueConstraint(
                fields=['article', 'user'],
                name='unique_article_like'
            )
        ]

    def __str__(self):
        return f"{self.user.username} aime {self.article.title}"


# ==========================================================
# J'AIME SUR LES COMMENTAIRES
# ==========================================================

class CommentLike(UUIDModel):

    # Commentaire concerné.
    comment = models.ForeignKey(
        Comment,
        on_delete=models.CASCADE,
        related_name='comment_likes'
    )

    # Utilisateur qui aime le commentaire.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='comment_likes'
    )

    # Date du J'aime.
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # Empêche les J'aime multiples du même utilisateur.
        constraints = [
            models.UniqueConstraint(
                fields=['comment', 'user'],
                name='unique_comment_like'
            )
        ]

    def __str__(self):
        return f"{self.user.username} aime un commentaire"


# ==========================================================
# PARTAGE DES PUBLICATIONS
# ==========================================================

class Share(UUIDModel):

    # Publication partagée.
    article = models.ForeignKey(
        Article,
        on_delete=models.CASCADE,
        related_name='shares'
    )

    # Utilisateur qui partage.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='shares'
    )

    # Date du partage.
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} partage {self.article.title}"


# ==========================================================
# DEMANDES D'AMITIÉ
# ==========================================================

class Friendship(UUIDModel):

    # Utilisateur qui envoie la demande.
    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='friend_requests_sent'
    )

    # Utilisateur qui reçoit la demande.
    receiver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='friend_requests_received'
    )

    # État de la demande.
    STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('accepted', 'Acceptée'),
        ('rejected', 'Refusée'),
    ]

    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='pending'
    )

    # Date de création.
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            # Empêche les demandes identiques en double.
            models.UniqueConstraint(
                fields=['requester', 'receiver'],
                name='unique_friend_request'
            ),

            # Empêche un utilisateur de s'envoyer une demande à lui-même.
            models.CheckConstraint(
                condition=~models.Q(requester=models.F('receiver')),
                name='friendship_no_self_request'
            ),
        ]

    def __str__(self):
        return f"{self.requester} -> {self.receiver}"


# ==========================================================
# ABONNEMENTS ENTRE UTILISATEURS
# ==========================================================

class Follow(UUIDModel):
    """Relation unilatérale : un utilisateur suit un autre utilisateur."""

    follower = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='following_relations'
    )
    followed = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='follower_relations'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['follower', 'followed'],
                name='unique_user_follow'
            ),
            models.CheckConstraint(
                condition=~models.Q(follower=models.F('followed')),
                name='follow_no_self_follow'
            ),
        ]
        indexes = [
            models.Index(fields=['follower', 'created_at']),
            models.Index(fields=['followed', 'created_at']),
        ]

    def __str__(self):
        return f"{self.follower} suit {self.followed}"


# ==========================================================
# GROUPES
# ==========================================================

class ChatGroup(UUIDModel):

    # Nom du groupe.
    name = models.CharField(max_length=100)

    # Description du groupe.
    description = models.TextField(blank=True)

    # Photo du groupe.
    photo = models.ImageField(
        upload_to='groups/',
        blank=True,
        null=True
    )

    # Créateur du groupe.
    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='created_groups'
    )

    # Date de création.
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


# ==========================================================
# MEMBRES DES GROUPES
# ==========================================================

class GroupMembership(UUIDModel):

    # Groupe concerné.
    group = models.ForeignKey(
        ChatGroup,
        on_delete=models.CASCADE,
        related_name='memberships'
    )

    # Membre concerné.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='group_memberships'
    )

    # Rôle du membre.
    ROLE_CHOICES = [
        ('admin', 'Administrateur du groupe'),
        ('member', 'Membre'),
    ]

    role = models.CharField(
        max_length=10,
        choices=ROLE_CHOICES,
        default='member'
    )

    # Date d'entrée dans le groupe.
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # Un utilisateur ne peut être ajouté qu'une fois au même groupe.
        constraints = [
            models.UniqueConstraint(
                fields=['group', 'user'],
                name='unique_group_member'
            )
        ]

    def __str__(self):
        return f"{self.user.username} - {self.group.name}"

# ==========================================================
# INVITATIONS AUX GROUPES
# ==========================================================

class GroupInvitation(UUIDModel):

    STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('accepted', 'Acceptée'),
        ('rejected', 'Refusée'),
    ]

    # Groupe auquel l'utilisateur est invité.
    group = models.ForeignKey(
        ChatGroup,
        on_delete=models.CASCADE,
        related_name='invitations'
    )

    # Administrateur qui envoie l'invitation.
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='group_invitations_sent'
    )

    # Utilisateur qui reçoit l'invitation.
    invitee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='group_invitations_received'
    )

    # État actuel de l'invitation.
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='pending'
    )

    # Dates de suivi.
    created_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(
        null=True,
        blank=True
    )

    class Meta:
        ordering = ['-created_at']

        constraints = [
            models.UniqueConstraint(
                fields=['group', 'invitee'],
                condition=models.Q(status='pending'),
                name='uniq_pending_group_invite'
            )
        ]

    def __str__(self):
        return (
            f'{self.invited_by.username} invite '
            f'{self.invitee.username} dans {self.group.name}'
        )

# ==========================================================
# PARAMÈTRES DES MESSAGES ÉPHÉMÈRES PAR CONVERSATION
# ==========================================================

class ConversationSetting(UUIDModel):
    """Réglages des messages éphémères d'une conversation privée ou d'un groupe."""

    START_CHOICES = [
        ('sent', 'Dès l’envoi'),
        ('received', 'Dès la réception'),
        ('read', 'Dès la lecture'),
    ]

    DURATION_CHOICES = [
        (30, '30 secondes'),
        (60, '1 minute'),
        (300, '5 minutes'),
        (3600, '1 heure'),
        (86400, '24 heures'),
        (604800, '7 jours'),
    ]

    # Pour une conversation privée, les deux utilisateurs sont rangés
    # par identifiant croissant afin d'éviter les doublons A-B / B-A.
    user_a = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='private_chat_settings_a'
    )
    user_b = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='private_chat_settings_b'
    )

    # Pour une conversation de groupe, seul le groupe est renseigné.
    group = models.ForeignKey(
        'ChatGroup',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='conversation_settings'
    )

    enabled = models.BooleanField(default=False)
    start_mode = models.CharField(
        max_length=10,
        choices=START_CHOICES,
        default='read'
    )
    duration_seconds = models.PositiveIntegerField(
        choices=DURATION_CHOICES,
        default=86400
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user_a', 'user_b'],
                condition=models.Q(group__isnull=True),
                name='unique_private_chat_settings'
            ),
            models.UniqueConstraint(
                fields=['group'],
                condition=models.Q(group__isnull=False),
                name='unique_group_chat_settings'
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        group__isnull=False,
                        user_a__isnull=True,
                        user_b__isnull=True
                    )
                    | models.Q(
                        group__isnull=True,
                        user_a__isnull=False,
                        user_b__isnull=False
                    )
                ),
                name='conversation_settings_exactly_one_target'
            ),
            # Une conversation privée ne peut pas être avec soi-même.
            models.CheckConstraint(
                condition=(
                    models.Q(group__isnull=False)
                    | ~models.Q(user_a=models.F('user_b'))
                ),
                name='private_users_not_same'
            ),
        ]

    def __str__(self):
        if self.group_id:
            return f'Réglages éphémères du groupe {self.group.name}'
        return f'Réglages éphémères : {self.user_a} / {self.user_b}'


# ==========================================================
# MESSAGES PRIVÉS ET MESSAGES DE GROUPE
# ==========================================================

class Message(UUIDModel):

    # Expéditeur du message.
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='sent_messages'
    )

    # Destinataire pour une conversation privée.
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='received_messages',
        blank=True,
        null=True
    )

    # Groupe destinataire pour un message collectif.
    group = models.ForeignKey(
        ChatGroup,
        on_delete=models.CASCADE,
        related_name='messages',
        blank=True,
        null=True
    )

    # Texte du message.
    content = models.TextField(blank=True)

    # Pièce jointe facultative.
    attachment = models.FileField(
        upload_to='messages/',
        blank=True,
        null=True
    )

    @property
    def attachment_mime(self):
        if not self.attachment:
            return ''

        mime_type, _ = mimetypes.guess_type(self.attachment.name)
        return mime_type or ''

    @property
    def is_image_attachment(self):
        return self.attachment_mime.startswith('image/')

    @property
    def is_video_attachment(self):
        return self.attachment_mime.startswith('video/')

    # Informations nécessaires au cycle de vie d'un message éphémère.
    # Une durée vide signifie que le message est permanent.
    ephemeral_duration_seconds = models.PositiveIntegerField(
        null=True,
        blank=True
    )
    ephemeral_start_mode = models.CharField(
        max_length=10,
        choices=[
            ('sent', 'Dès l’envoi'),
            ('received', 'Dès la réception'),
            ('read', 'Dès la lecture'),
        ],
        blank=True,
        default=''
    )
    delivered_at = models.DateTimeField(null=True, blank=True)
    ephemeral_started_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)

    # Date d'envoi.
    created_at = models.DateTimeField(auto_now_add=True)

    # Renseigné lorsque l'expéditeur modifie le texte du message.
    edited_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        # Un message doit obligatoirement avoir une seule destination :
        # soit un destinataire privé, soit un groupe.
        # Il est impossible d'avoir les deux destinations simultanément.
        constraints = [
            models.CheckConstraint(
                condition=(
                    (
                        models.Q(recipient__isnull=False)
                        & models.Q(group__isnull=True)
                    )
                    |
                    (
                        models.Q(recipient__isnull=True)
                        & models.Q(group__isnull=False)
                    )
                ),
                name='message_exactly_one_destination'
            )
        ]

    # Représentation du message.
    def __str__(self):
        return f"Message de {self.sender.username}"


# ==========================================================
# ACCUSÉS DE LECTURE DES MESSAGES
# ==========================================================

class MessageRead(UUIDModel):

    # Message concerné.
    message = models.ForeignKey(
        Message,
        on_delete=models.CASCADE,
        related_name='read_receipts'
    )

    # Utilisateur qui a lu le message.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='message_reads'
    )

    # Moment où le message a été lu.
    read_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # Une seule confirmation de lecture par utilisateur et message.
        constraints = [
            models.UniqueConstraint(
                fields=['message', 'user'],
                name='unique_message_read'
            )
        ]


# ==========================================================
# ÉTAT PERSONNEL D'UNE CONVERSATION
# ==========================================================

class ConversationState(UUIDModel):
    """Mémorise l'effacement d'une conversation pour un seul utilisateur."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='conversation_states'
    )
    # Conversation privée : peer est l'autre participant.
    peer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='conversation_states_with_me'
    )
    # Conversation de groupe : group est renseigné à la place de peer.
    group = models.ForeignKey(
        ChatGroup,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='user_conversation_states'
    )
    cleared_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'peer'],
                condition=models.Q(group__isnull=True),
                name='unique_user_private_conversation_state'
            ),
            models.UniqueConstraint(
                fields=['user', 'group'],
                condition=models.Q(group__isnull=False),
                name='unique_user_group_conversation_state'
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(peer__isnull=False, group__isnull=True)
                    | models.Q(peer__isnull=True, group__isnull=False)
                ),
                name='conversation_state_exactly_one_target'
            ),
        ]

    def __str__(self):
        target = self.group or self.peer
        return f'Conversation masquée pour {self.user} : {target}'


class MessageHiddenForUser(UUIDModel):
    """Masque un message dans l'historique d'un utilisateur uniquement."""

    message = models.ForeignKey(
        Message,
        on_delete=models.CASCADE,
        related_name='hidden_for_users'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='hidden_messages'
    )
    hidden_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['message', 'user'],
                name='unique_message_hidden_for_user'
            )
        ]

    def __str__(self):
        return f'Message {self.message_id} masqué pour {self.user}'


# ==========================================================
# STATUTS : PHOTO OU VIDÉO QUI EXPIRent APRÈS 24 HEURES
# ==========================================================

class Status(UUIDModel):

    # Auteur du statut.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='statuses'
    )

    # Texte facultatif du statut.
    text = models.CharField(max_length=200, blank=True)

    # Image facultative au niveau du modèle.
    # La vue de création impose une image valide pour publier un statut.
    media = models.FileField(
        upload_to='statuses/',
        blank=True,
        null=True
    )

    # Date de publication.
    created_at = models.DateTimeField(auto_now_add=True)

    # Date d'expiration calculée automatiquement.
    expires_at = models.DateTimeField(default=status_expiration)

    # Vérifie si le statut a expiré.
    @property

    def is_expired(self):
        return self.expires_at <= timezone.now()

    def __str__(self):
        return f"Statut de {self.user.username}"

# ==========================================================
# SUIVI DES CONSULTATIONS DES STORIES
# ==========================================================

class StatusView(UUIDModel):

    # Story consultée.
    status = models.ForeignKey(
        Status,
        on_delete=models.CASCADE,
        related_name='view_records'
    )

    # Utilisateur ayant consulté la story.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='viewed_statuses'
    )

    # Date et heure de consultation.
    viewed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['status', 'user'],
                name='unique_status_view_user'
            ),
        ]

        indexes = [
            models.Index(fields=['user', 'viewed_at']),
            models.Index(fields=['status', 'viewed_at']),
        ]

    def __str__(self):
        return (
            f"{self.user.username} a consulté "
            f"le statut de {self.status.user.username}"
        )


# ==========================================================
# NOTIFICATIONS
# ==========================================================

class Notification(UUIDModel):

    # Types de notifications disponibles.
    NOTIFICATION_TYPES = [
        ('like', "Nouveau J'aime"),
        ('comment', 'Nouveau commentaire'),
        ('reply', 'Nouvelle réponse'),
        ('comment_like', "J'aime sur un commentaire"),
        ('friend_request', 'Demande d’amitié'),
        ('friend_accepted', 'Demande d’amitié acceptée'),
        ('follow', 'Nouvel abonné'),
        ('new_article', 'Nouvelle publication'),
        ('message', 'Nouveau message'),
        ('group_invite', 'Invitation à un groupe'),
        ('warning', 'Avertissement administratif'),
        ('moderation', 'Modération'),
    ]

    # Destinataire de la notification.
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications'
    )

    # Utilisateur à l'origine de la notification.
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='sent_notifications',
        null=True,
        blank=True
    )

    # Publication éventuellement concernée.
    article = models.ForeignKey(
        Article,
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )

    # Commentaire éventuellement concerné.
    comment = models.ForeignKey(
        Comment,
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )

    # Invitation de groupe éventuellement concernée.
    group_invitation = models.ForeignKey(
        GroupInvitation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='notifications'
    )

    # Type de notification.
    notification_type = models.CharField(
        max_length=20,
        choices=NOTIFICATION_TYPES
    )

    # Texte de la notification.
    message = models.CharField(max_length=255, blank=True)

    # État de lecture.
    is_read = models.BooleanField(default=False)

    # Date de création.
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.message or self.get_notification_type_display()


# ==========================================================
# MESSAGES ENTRE LES UTILISATEURS ET L'ADMINISTRATION
# ==========================================================

class SupportMessage(UUIDModel):

    # Utilisateur concerné par la conversation.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='support_messages'
    )

    # Expéditeur réel du message : utilisateur ou administrateur.
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='support_messages_sent'
    )

    # Contenu du message.
    content = models.TextField()

    # Date d'envoi.
    created_at = models.DateTimeField(auto_now_add=True)

    # Indique si l'administrateur a lu le message.
    is_read = models.BooleanField(default=False)

    def __str__(self):
        return f"Support : {self.user.username}"



# ==========================================================
# SIGNALEMENTS DE CONTENU
# ==========================================================

class ContentReport(UUIDModel):

    # Membre qui effectue le signalement.
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='reports_sent'
    )

    # Publication éventuellement signalée.
    article = models.ForeignKey(
        Article,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name='reports'
    )

    # Commentaire éventuellement signalé.
    comment = models.ForeignKey(
        Comment,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name='reports'
    )

    # Profil éventuellement signalé.
    profile = models.ForeignKey(
        Profile,
        on_delete=models.CASCADE,
        blank=True,
        null=True,
        related_name='reports'
    )

    # Motif obligatoire du signalement.
    reason = models.TextField(
        validators=[MaxLengthValidator(500)]
    )

    # Précisions facultatives (500 caractères maximum).
    details = models.TextField(
        max_length=500,
        blank=True,
        validators=[MaxLengthValidator(500)]
    )

    # Ancien indicateur conservé pour la compatibilité
    # avec les anciennes fonctionnalités.
    is_resolved = models.BooleanField(default=False)

    # Statut détaillé du signalement.
    STATUS_CHOICES = [
        ('pending', 'Non traité'),
        ('resolved', 'Traité'),
        ('rejected', 'Rejeté'),
    ]

    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='pending',
        db_index=True
    )

    # Note interne laissée par l'administrateur
    # lors du traitement ou du rejet.
    moderation_note = models.TextField(
        blank=True,
        default=''
    )

    # Date de création.
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            # Un signalement doit concerner exactement une cible.
            models.CheckConstraint(
                condition=(
                    models.Q(
                        article__isnull=False,
                        comment__isnull=True,
                        profile__isnull=True
                    )
                    | models.Q(
                        article__isnull=True,
                        comment__isnull=False,
                        profile__isnull=True
                    )
                    | models.Q(
                        article__isnull=True,
                        comment__isnull=True,
                        profile__isnull=False
                    )
                ),
                name='report_one_target_only'
            ),

            # Un membre ne peut signaler deux fois la même publication.
            models.UniqueConstraint(
                fields=['reporter', 'article'],
                condition=models.Q(article__isnull=False),
                name='unique_reporter_article'
            ),

            # Un membre ne peut signaler deux fois le même commentaire.
            models.UniqueConstraint(
                fields=['reporter', 'comment'],
                condition=models.Q(comment__isnull=False),
                name='unique_reporter_comment'
            ),

            # Un membre ne peut signaler deux fois le même profil.
            models.UniqueConstraint(
                fields=['reporter', 'profile'],
                condition=models.Q(profile__isnull=False),
                name='unique_reporter_profile'
            ),
        ]

    def __str__(self):
        return f"Signalement de {self.reporter.username}"



# ==========================================================
# SUIVI DU TEMPS PASSÉ SUR L'APPLICATION
# ==========================================================

class ActivitySession(UUIDModel):

    # Utilisateur concerné.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='activity_sessions'
    )

    # Début de la session.
    started_at = models.DateTimeField(auto_now_add=True)

    # Dernière activité détectée.
    last_seen = models.DateTimeField(default=timezone.now)

    # Fin de la session.
    ended_at = models.DateTimeField(
        blank=True,
        null=True
    )

    # Calcule la durée en secondes.
    @property
    def duration_seconds(self):
        end = self.ended_at or self.last_seen
        return max(0, int((end - self.started_at).total_seconds()))

    def __str__(self):
        return f"Activité de {self.user.username}"


# ==========================================================
# JOURNAL D'AUDIT DES ACTIONS ADMINISTRATIVES
# ==========================================================

class AuditLog(UUIDModel):

    # Administrateur ayant effectué l'action.
    # SET_NULL conserve le journal même si son compte est supprimé.
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='admin_audit_logs'
    )

    # Nature de l'action effectuée.
    action = models.CharField(max_length=100)

    # Type de l'objet concerné : User, Article, Comment, etc.
    target_type = models.CharField(max_length=100)

    # Identifiant de la cible, conservé sous forme de texte.
    target_id = models.CharField(max_length=64)

    # Nom ou description courte de la cible.
    target_label = models.CharField(
        max_length=255,
        blank=True,
        default=''
    )

    # Informations complémentaires sur l'opération.
    details = models.TextField(blank=True, default='')

    # Date et heure de l'opération.
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True
    )

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Journal d'audit"
        verbose_name_plural = "Journaux d'audit"

    def __str__(self):
        return f"{self.action} - {self.target_label}"



# ==========================================================
# PARAMÈTRES GÉNÉRAUX DE BRIGI + CHAT
# ==========================================================

class SiteSetting(UUIDModel):

    # Cette clé unique garantit qu'une seule configuration
    # générale peut exister dans la base de données.
    singleton_key = models.BooleanField(
        default=True,
        unique=True,
        editable=False
    )

    # Autorise ou non la récupération du mot de passe par e-mail.
    # Désactivée par défaut pour éviter tout envoi prématuré.
    password_recovery_enabled = models.BooleanField(
        default=False,
        verbose_name="Récupération du mot de passe par e-mail"
    )

    # Date de la dernière modification.
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Paramètre général"
        verbose_name_plural = "Paramètres généraux"

    def __str__(self):
        return "Paramètres généraux de Brigi + Chat"
