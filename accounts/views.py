
# ==========================================================
# IMPORTATIONS
# ==========================================================

from datetime import timedelta
import logging
from functools import wraps
import mimetypes
import re
import math

import csv

from django.http import (
    FileResponse,
    HttpResponse,
    StreamingHttpResponse,
    JsonResponse,
)

from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404
from django.conf import settings
from django.http import JsonResponse
from django.template.loader import render_to_string
from django.http import HttpResponseNotAllowed
from django.urls import reverse
from django.contrib.auth import authenticate, login, logout, get_user_model
from django.contrib.auth import update_session_auth_hash, password_validation
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.core.mail import send_mail
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.contrib.auth.decorators import login_required, user_passes_test
from django.views.decorators.http import require_POST, require_GET
from django.contrib import messages
from django.contrib.sessions.models import Session
from django.db.models import Count, Sum, Q, Exists, OuterRef, Value, BooleanField, Case, When, F, FloatField, ExpressionWrapper
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.http import HttpResponseForbidden, FileResponse, Http404
from django.core.paginator import Paginator

from .models import (
    Profile, Article, ArticleImage, ArticleView, ArticleFeedback, ArticleEngagement, FeedPreference, Comment, Like, CommentLike, ConversationSetting,
    Share, Friendship, Follow, ChatGroup, GroupMembership, GroupInvitation,
    Message, MessageRead, ConversationState, MessageHiddenForUser, Status, Notification,
    SupportMessage, ContentReport, ActivitySession, Hashtag, StatusView, ArticleHashtag, AuditLog, SiteSetting
)

from PIL import Image as PILImage, UnidentifiedImageError


# Récupération du modèle utilisateur utilisé par Django.
User = get_user_model()
logger = logging.getLogger(__name__)

# ==========================================================
# LIMITES DES FICHIERS PUBLIÉS
# ==========================================================

MAX_IMAGE_TOTAL_SIZE = 8 * 1024 * 1024  # 8 Mo cumulés pour la galerie
MAX_IMAGES_PER_ARTICLE = 4
MAX_ARTICLE_TEXT_LENGTH = 2000
MAX_VIDEO_SIZE = 50 * 1024 * 1024      # 50 Mo


# ==========================================================
# LIMITES DES PIÈCES JOINTES DE LA MESSAGERIE
# ==========================================================

MAX_MESSAGE_ATTACHMENT_SIZE = 50 * 1024 * 1024  # 50 Mo

ALLOWED_MESSAGE_DOCUMENTS = {
    '.pdf', '.doc', '.docx',
    '.xls', '.xlsx', '.ppt', '.pptx',
    '.txt', '.csv', '.zip',
}

ALLOWED_IMAGE_FORMATS = {
    '.jpg': 'JPEG',
    '.jpeg': 'JPEG',
    '.png': 'PNG',
    '.webp': 'WEBP',
}

ALLOWED_VIDEO_EXTENSIONS = {
    '.mp4',
    '.webm',
    '.mov',
}

# Limites spécifiques aux statuts éphémères.
MAX_STATUS_TEXT_LENGTH = 200
MAX_STATUS_IMAGE_SIZE = 2 * 1024 * 1024  # 2 Mo
ALLOWED_STATUS_IMAGE_FORMATS = {
    '.jpg': 'JPEG',
    '.jpeg': 'JPEG',
    '.png': 'PNG',
}

# ==========================================================
# FONCTIONS UTILITAIRES
# ==========================================================

def notify(
    recipient,
    actor,
    notification_type,
    message,
    article=None,
    comment=None,
    group_invitation=None
):
    # Évite de notifier un utilisateur pour sa propre action.
    if recipient and actor and recipient != actor:
        Notification.objects.create(
            recipient=recipient,
            actor=actor,
            notification_type=notification_type,
            message=message,
            article=article,
            comment=comment,
            group_invitation=group_invitation
        )


def user_is_admin(user):
    # Vérifie que l'utilisateur possède les privilèges administratifs.
    return (
        user.is_authenticated
        and user.is_active
        and user.is_staff
    )



def user_is_suspended(user):
    """
    Vérifie si un utilisateur possède une suspension
    dont la date de fin n'est pas encore dépassée.
    """

    # Un utilisateur non authentifié ne peut pas être suspendu ici.
    if not user.is_authenticated:
        return False

    # Vérifie directement la date de fin de suspension en base.
    # Un profil absent ou une suspension expirée ne bloque pas le compte.
    return Profile.objects.filter(
        user=user,
        suspended_until__gt=timezone.now()
    ).exists()



def article_is_visible_to_user(article, user):
    """Une publication privée n'est visible que par son auteur."""
    if article.visibility == 'public':
        return True
    return bool(user.is_authenticated and user.pk == article.author_id)


def get_visible_article(request, article_id, queryset=None):
    """Charge une publication publiée et vérifie son droit de visibilité."""
    article_queryset = queryset if queryset is not None else Article.objects
    article = get_object_or_404(
        article_queryset,
        id=article_id,
        is_published=True,
        is_blocked=False
    )
    if not article_is_visible_to_user(article, request.user):
        # 404 évite de révéler l'existence d'une publication privée.
        raise Http404("Publication introuvable.")
    return article


def safe_return_url(request, fallback='/'):
    """N'accepte que les redirections vers l'hôte courant."""
    candidate = request.POST.get('next', '') or request.META.get('HTTP_REFERER', '')
    if candidate and url_has_allowed_host_and_scheme(
        candidate,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure()
    ):
        return candidate
    return fallback


# ==========================================================
# CONNEXION ADMINISTRATIVE PRIVÉE
# ==========================================================

def admin_login_view(request):

    # Un administrateur déjà connecté accède directement au tableau de bord.
    if request.user.is_authenticated and user_is_admin(request.user):
        return redirect('admin_dashboard')

    error = None

    if request.method == 'POST':

        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        user = authenticate(
            request,
            username=username,
            password=password
        )

        # L'accès est réservé aux comptes administrateurs autorisés.
        if (
            user is not None
            and user.is_active
            and user.is_staff

        ):

            if user_is_suspended(user):
                error = "Accès temporairement indisponible."

            else:
                login(request, user)
                return redirect('admin_dashboard')

        else:
            # Message identique pour un mauvais mot de passe,
            # un compte inexistant ou un compte non administrateur.
            error = "Identifiants incorrects ou accès non autorisé."

    return render(request, 'accounts/admin_login.html', {
        'error': error
    })


def active_group_membership(group, user):
    # Vérifie l'appartenance d'un utilisateur à un groupe.
    return GroupMembership.objects.filter(
        group=group,
        user=user
    ).exists()

def users_are_accepted_friends(user_one, user_two):
    """
    Vérifie que deux utilisateurs possèdent une amitié acceptée.

    La demande peut avoir été envoyée dans l'un ou l'autre sens.
    Une demande pending ou rejected ne donne aucun accès.
    """

    if not user_one.is_authenticated or not user_two.is_authenticated:
        return False

    if user_one.pk == user_two.pk:
        return False

    return Friendship.objects.filter(
        status='accepted'
    ).filter(
        Q(requester=user_one, receiver=user_two)
        | Q(requester=user_two, receiver=user_one)
    ).exists()

# ==========================================================
# UTILISATEURS AUTORISÉS À CONSULTER LES STATUTS
# ==========================================================

def get_status_visible_user_ids(user):
    """
    Retourne l'identifiant de l'utilisateur connecté
    et ceux des membres auxquels il est abonné,
    à condition que leur profil soit public.
    """

    if not user.is_authenticated:
        return set()

    # L'utilisateur peut toujours consulter ses propres statuts.
    visible_user_ids = {user.pk}

    # Ajouter uniquement les utilisateurs suivis,
    # actifs et possédant un profil public.
    followed_ids = Follow.objects.filter(
        follower=user,
        followed__is_active=True,
        followed__profile__is_public=True
    ).values_list(
        'followed_id',
        flat=True
    )

    visible_user_ids.update(followed_ids)

    return visible_user_ids

def active_account_required(view_func):
    # À placer sous @login_required : bloque les actions des comptes suspendus.
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if user_is_suspended(request.user):
            return HttpResponseForbidden("Votre compte est temporairement suspendu.")
        return view_func(request, *args, **kwargs)
    return wrapper


def track_activity(user):
    # Met à jour la session d'activité la plus récente ou en ouvre une.
    now = timezone.now()
    session = ActivitySession.objects.filter(
        user=user,
        ended_at__isnull=True
    ).order_by('-started_at').first()

    if session is None:
        ActivitySession.objects.create(
            user=user,
            started_at=now,
            last_seen=now
        )
    else:
        # Évite de compter une période d'inactivité trop longue.
        if (now - session.last_seen).total_seconds() > 30 * 60:
            session.ended_at = session.last_seen
            session.save(update_fields=['ended_at'])
            ActivitySession.objects.create(
                user=user,
                started_at=now,
                last_seen=now
            )
        else:
            session.last_seen = now
            session.save(update_fields=['last_seen'])


# ==========================================================
# PRÉSENCE : ENREGISTRER UNE ACTIVITÉ RÉELLE
# ==========================================================

@login_required
@active_account_required
def presence_activity(request):

    if request.method != 'POST':
        return JsonResponse(
            {'error': 'Méthode non autorisée.'},
            status=405
        )

    now = timezone.now()

    session = ActivitySession.objects.filter(
        user=request.user,
        ended_at__isnull=True
    ).order_by('-started_at').first()

    if session is None:

        ActivitySession.objects.create(
            user=request.user,
            last_seen=now
        )

    elif (now - session.last_seen).total_seconds() > 30 * 60:

        session.ended_at = session.last_seen
        session.save(update_fields=['ended_at'])

        ActivitySession.objects.create(
            user=request.user,
            last_seen=now
        )

    else:

        session.last_seen = now
        session.save(update_fields=['last_seen'])

    return JsonResponse({'success': True})


# ==========================================================
# PRÉSENCE : CONSULTER LE STATUT D'UN MEMBRE
# ==========================================================

@login_required
@active_account_required
def presence_status(request, username):

    if request.method != 'GET':
        return JsonResponse(
            {'error': 'Méthode non autorisée.'},
            status=405
        )

    profile_user = get_object_or_404(
        User,
        username=username
    )

    now = timezone.now()
    cutoff = now - timedelta(minutes=5)

    session = ActivitySession.objects.filter(
        user=profile_user
    ).order_by('-started_at').first()

    last_seen = None

    if session:
        last_seen = session.last_seen
    elif profile_user.last_login:
        last_seen = profile_user.last_login

    is_online = bool(
        session
        and session.ended_at is None
        and session.last_seen >= cutoff
    )

    return JsonResponse({
        'username': profile_user.username,
        'online': is_online,
        'last_seen': last_seen.isoformat() if last_seen else None,
    })




def calculate_personalized_feed_score(
    article,
    author_scores,
    topic_scores,
    viewed_article_ids,
    known_author_ids,
    known_topic_ids,
    article_topic_ids,
    now
):
    """
    Score personnalisé sur 100 points.

    25 : intérêts personnels
    25 : fraîcheur
    15 : popularité
    20 : découverte
    15 : diversité et répétition
    """

    # 1. INTÉRÊTS PERSONNELS : 25 POINTS

    author_score = author_scores.get(article.author_id, 0.0)

    topics = article_topic_ids.get(article.id, set())

    topic_score = min(
        sum(topic_scores.get(topic_id, 0.0) for topic_id in topics),
        1.0
    )

    personal_score = (
        author_score * 12.5
        + topic_score * 12.5
    )

    # 2. FRAÎCHEUR : 25 POINTS

    age_hours = max(
        0,
        (now - article.created_at).total_seconds() / 3600
    )

    freshness_score = 25 * (0.5 ** (age_hours / 72))

    # 3. POPULARITÉ : 15 POINTS

    likes = getattr(article, 'total_likes', 0)
    comments = getattr(article, 'total_comments', 0)
    shares = getattr(article, 'total_shares', 0)

    popularity_raw = (
        likes * 0.15
        + comments * 0.35
        + shares * 0.50
    )

    popularity_score = min(
        15,
        3 * math.log1p(popularity_raw)
    )

    # 4. DÉCOUVERTE : 20 POINTS

    author_discovery = (
        10 if article.author_id not in known_author_ids else 4
    )

    if topics:
        unknown_count = sum(
            1 for topic_id in topics
            if topic_id not in known_topic_ids
        )

        topic_discovery = (
            10 * unknown_count / len(topics)
            + 4 * (len(topics) - unknown_count) / len(topics)
        )
    else:
        topic_discovery = 5

    discovery_score = author_discovery + topic_discovery

    # 5. DIVERSITÉ ET RÉPÉTITION : 15 POINTS

    repetition_score = (
        8 if article.id in viewed_article_ids else 15
    )

    return (
        personal_score
        + freshness_score
        + popularity_score
        + discovery_score
        + repetition_score
    )


def build_personalized_feed(articles, user, now):
    """
    Construit le fil personnalisé à partir des interactions
    des 120 derniers jours.

    Les cinq catégories positives ont le même poids :
    J'aime, commentaire, partage, visionnage vidéo,
    consultation réelle.

    L'influence diminue de moitié tous les 30 jours.
    """

    from collections import defaultdict

    history_start = now - timedelta(days=120)

    author_raw_scores = defaultdict(float)
    topic_raw_scores = defaultdict(float)

    viewed_article_ids = set()

    # 1. EXCLUSION DES PUBLICATIONS SIGNALÉES

    excluded_article_ids = ArticleFeedback.objects.filter(
        user=user
    ).values_list('article_id', flat=True)

    articles = articles.exclude(
        id__in=excluded_article_ids
    )

    # 2. RÉCUPÉRATION DES INTERACTIONS

    interactions = []

    engagements = ArticleEngagement.objects.filter(
        user=user,
        created_at__gte=history_start,
        event_type__in=['impression', 'view', 'video_watch']
    ).select_related(
        'article',
        'article__author'
    ).order_by('created_at')

    video_seconds = defaultdict(int)
    video_last_event = {}

    for event in engagements:

        # Une impression seule n'est pas un intérêt positif.
        if event.event_type == 'impression':
            continue

        # Une consultation réelle est déjà validée
        # par le JavaScript après 3 secondes cumulées.
        if event.event_type == 'view':

            viewed_article_ids.add(event.article_id)

            interactions.append((
                event.article,
                event.created_at,
                'view',
                1.0
            ))

        elif event.event_type == 'video_watch':

            seconds = max(0, event.watch_seconds or 0)

            if seconds > 0:
                viewed_article_ids.add(event.article_id)

                video_seconds[event.article_id] += seconds

                video_last_event[event.article_id] = (
                    event.article,
                    event.created_at
                )

    # Regroupe les segments vidéo par publication.
    # Un visionnage inférieur à 5 secondes n'est pas retenu.
    for article_id, total_seconds in video_seconds.items():

        if total_seconds >= 5:

            article, last_event_at = video_last_event[article_id]

            # Saturation à 30 secondes pour éviter
            # qu'une seule vidéo monopolise l'intérêt.
            strength = min(total_seconds / 30, 1.0)

            interactions.append((
                article,
                last_event_at,
                'video_watch',
                strength
            ))

    # 3. LIKES, COMMENTAIRES ET PARTAGES

    likes = Like.objects.filter(
        user=user,
        created_at__gte=history_start
    ).select_related('article', 'article__author')

    comments = Comment.objects.filter(
        user=user,
        created_at__gte=history_start
    ).select_related('article', 'article__author')

    shares = Share.objects.filter(
        user=user,
        created_at__gte=history_start
    ).select_related('article', 'article__author')

    for item in likes:
        interactions.append((
            item.article,
            item.created_at,
            'like',
            1.0
        ))

    for item in comments:
        interactions.append((
            item.article,
            item.created_at,
            'comment',
            1.0
        ))

    for item in shares:
        interactions.append((
            item.article,
            item.created_at,
            'share',
            1.0
        ))

    # 4. RÉCUPÉRATION GROUPÉE DES HASHTAGS

    interaction_article_ids = {
        article.id for article, _, _, _ in interactions
    }

    article_topic_ids = defaultdict(set)

    if interaction_article_ids:
        hashtag_relations = ArticleHashtag.objects.filter(
            article_id__in=interaction_article_ids
        ).values_list('article_id', 'hashtag_id')

        for article_id, hashtag_id in hashtag_relations:
            article_topic_ids[article_id].add(hashtag_id)

    # 5. NORMALISATION DES CINQ CATÉGORIES

    interaction_types = (
        'like',
        'comment',
        'share',
        'video_watch',
        'view'
    )

    category_strength = {
        kind: sum(
            strength
            for _, _, interaction_kind, strength in interactions
            if interaction_kind == kind
        )
        for kind in interaction_types
    }

    for article, created_at, kind, strength in interactions:

        total_strength = category_strength[kind]

        if total_strength <= 0:
            continue

        age_days = max(
            0,
            (now - created_at).total_seconds() / 86400
        )

        decay = 0.5 ** (age_days // 30)

        # Chaque catégorie dispose de 20 % de l'influence.
        contribution = (
            0.20
            * (strength / total_strength)
            * decay
        )

        author_raw_scores[article.author_id] += contribution

        topics = article_topic_ids.get(article.id, set())

        if topics:
            topic_contribution = contribution / len(topics)

            for hashtag_id in topics:
                topic_raw_scores[hashtag_id] += topic_contribution

    # 6. SATURATION PROGRESSIVE DES INTÉRÊTS

    author_scores = {
        author_id: 1 - math.exp(-3 * score)
        for author_id, score in author_raw_scores.items()
    }

    topic_scores = {
        topic_id: 1 - math.exp(-3 * score)
        for topic_id, score in topic_raw_scores.items()
    }

    known_author_ids = set(author_scores)
    known_topic_ids = set(topic_scores)

    # 7. RÉCUPÉRATION GROUPÉE DES HASHTAGS DES PUBLICATIONS
    # À CLASSER

    ranked_articles = list(
        articles.select_related('author').prefetch_related(
            'article_hashtags'
        )
    )

    for article in ranked_articles:
        article_topic_ids.setdefault(
            article.id,
            {
                relation.hashtag_id
                for relation in article.article_hashtags.all()
            }
        )

    # 8. CLASSEMENT FINAL

    for article in ranked_articles:

        article.feed_score = calculate_personalized_feed_score(
            article=article,
            author_scores=author_scores,
            topic_scores=topic_scores,
            viewed_article_ids=viewed_article_ids,
            known_author_ids=known_author_ids,
            known_topic_ids=known_topic_ids,
            article_topic_ids=article_topic_ids,
            now=now
        )

    ranked_articles.sort(
        key=lambda article: (
            article.feed_score,
            article.created_at
        ),
        reverse=True
    )

    return ranked_articles



@login_required
@active_account_required
@require_POST
def track_article_engagement(request, article_id):
    article = get_visible_article(request, article_id)

    event_type = request.POST.get('event_type', '').strip()

    if event_type not in {'impression', 'view', 'video_watch'}:
        return JsonResponse(
            {'ok': False, 'error': 'Événement invalide.'},
            status=400
        )

    try:
        watch_seconds = int(request.POST.get('watch_seconds', 0))
        watch_position_seconds = int(
            request.POST.get('watch_position_seconds', 0)
        )
    except (TypeError, ValueError):
        return JsonResponse(
            {'ok': False, 'error': 'Durée invalide.'},
            status=400
        )

    watch_seconds = max(0, min(watch_seconds, 10))
    watch_position_seconds = max(0, min(watch_position_seconds, 86400))

    if event_type != 'video_watch':
        watch_seconds = 0
        watch_position_seconds = 0
    elif watch_seconds == 0:
        return JsonResponse({'ok': True, 'recorded': False})

    # Les impressions et consultations sont limitées
    # pour éviter les enregistrements répétitifs.
    # Les segments vidéo restent cumulables.
    if event_type in {'impression', 'view'}:
        recent_event = ArticleEngagement.objects.filter(
            article=article,
            user=request.user,
            event_type=event_type,
            created_at__gte=timezone.now() - timedelta(seconds=10)
        ).exists()

        if recent_event:
            return JsonResponse({'ok': True, 'recorded': False})

    ArticleEngagement.objects.create(
        article=article,
        user=request.user,
        session_key='',
        event_type=event_type,
        watch_seconds=watch_seconds,
        watch_position_seconds=watch_position_seconds
    )

    return JsonResponse({'ok': True, 'recorded': True})



# ==========================================================
# ACCUEIL PUBLIC DE BRIGI + CHAT
# ==========================================================

def home_view(request, immersive=False):

    # ==================================================
    # CONFIGURATION DES FILTRES DU FIL
    # ==================================================

    feed_mode = 'personalized'

    # Filtre principal : toutes les publications ou abonnements.
    feed_scope = request.GET.get('scope', 'all').strip().lower()

    if feed_scope not in {'all', 'following'}:
        feed_scope = 'all'

    # Filtre secondaire : tout, images ou vidéos.
    media_type = request.GET.get('media_type', 'all').strip().lower()

    if media_type not in {'all', 'images', 'videos'}:
        media_type = 'all'

    # ==================================================
    # PRÉFÉRENCES DU FIL DE L'UTILISATEUR
    # ==================================================

    if request.user.is_authenticated:

        preference, _ = FeedPreference.objects.get_or_create(
            user=request.user,
            defaults={'feed_mode': 'personalized'}
        )

        feed_mode = preference.feed_mode

    # ==================================================
    # RÉCUPÉRATION DES PUBLICATIONS PUBLIQUES
    # ==================================================

    articles = Article.objects.filter(
        is_published=True,
        is_blocked=False,
        visibility='public'
    ).select_related(
        'author',
        'author__profile'
    ).prefetch_related(
        'gallery_images'
    ).annotate(
        total_likes=Count('likes', distinct=True),
        total_comments=Count('comments', distinct=True),
        total_views=Count('views', distinct=True),
        total_shares=Count('shares', distinct=True)
    )

    # ==================================================
    # FILTRE PAR TYPE DE CONTENU
    # ==================================================

    if media_type == 'images':

        # Publications contenant une image principale
        # ou au moins une image dans leur galerie.
        articles = articles.filter(
            (
                Q(image__isnull=False) & ~Q(image='')
            ) |
            Q(gallery_images__isnull=False)
        ).distinct()

    elif media_type == 'videos':

        # Publications contenant une vidéo.
        articles = articles.filter(
            video__isnull=False
        ).exclude(
            video=''
        )

    # ==================================================
    # UTILISATEUR CONNECTÉ
    # ==================================================

    if request.user.is_authenticated:

        articles = articles.annotate(
            user_liked=Exists(
                Like.objects.filter(
                    article_id=OuterRef('pk'),
                    user_id=request.user.pk
                )
            ),
            is_following_author=Exists(
                Follow.objects.filter(
                    follower_id=request.user.pk,
                    followed_id=OuterRef('author_id')
                )
            )
        )

        # Filtrer les publications des personnes suivies.
        if feed_scope == 'following':

            followed_ids = Follow.objects.filter(
                follower=request.user
            ).values_list('followed_id', flat=True)

            articles = articles.filter(
                author_id__in=followed_ids
            )

        # ==================================================
        # STORIES DES UTILISATEURS SUIVIS
        # ==================================================

        visible_user_ids = get_status_visible_user_ids(
            request.user
        )

        status_now = timezone.now()

        active_statuses = Status.objects.filter(
            user_id__in=visible_user_ids,
            expires_at__gt=status_now
        ).select_related(
            'user',
            'user__profile'
        ).annotate(
            is_viewed=Exists(
                StatusView.objects.filter(
                    status_id=OuterRef('pk'),
                    user=request.user
                )
            )
        ).order_by('-created_at')

        # Dernière story de l'utilisateur connecté.
        own_status = active_statuses.filter(
            user=request.user
        ).first()

        # Récupérer les stories des membres suivis.
        friend_statuses = active_statuses.exclude(
            user=request.user
        )

        statuses_by_user = {}

        for status in friend_statuses:

            # Conserver la story la plus récente de chaque membre.
            if status.user_id not in statuses_by_user:

                status.has_unseen = False

                statuses_by_user[status.user_id] = status

            # L'anneau reste non consulté si au moins une story
            # active de ce membre n'a pas encore été vue.
            if not status.is_viewed:

                statuses_by_user[status.user_id].has_unseen = True

        statuses = list(statuses_by_user.values())

    # ==================================================
    # VISITEUR NON CONNECTÉ
    # ==================================================

    else:

        articles = articles.annotate(
            user_liked=Value(
                False,
                output_field=BooleanField()
            ),
            is_following_author=Value(
                False,
                output_field=BooleanField()
            )
        )

        statuses = []
        own_status = None

        # Un visiteur ne peut pas consulter le fil Abonnements.
        if feed_scope == 'following':
            articles = articles.none()

    # ==================================================
    # TRI DES PUBLICATIONS
    # ==================================================

    now = timezone.now()

    if (
        request.user.is_authenticated
        and feed_scope == 'all'
        and feed_mode == 'personalized'
    ):

        articles = build_personalized_feed(
            articles,
            request.user,
            now
        )

    else:

        # Le fil Abonnements reste chronologique.
        articles = articles.order_by('-created_at')

    # ==================================================
    # SÉPARATION DES VIDÉOS ET PUBLICATIONS CLASSIQUES
    # ==================================================

    # Le classement personnalisé est déjà terminé.
    # On conserve donc son ordre avant de séparer les contenus.

    articles = list(articles)

    video_articles = [
        article for article in articles
        if article.video
    ]

    regular_articles = [
        article for article in articles
        if not article.video
    ]

    # ==================================================
    # PAGINATION DES PUBLICATIONS CLASSIQUES
    # ==================================================

    # Les vidéos ne consomment plus les places de pagination.
    paginator = Paginator(regular_articles, 10)

    page_obj = paginator.get_page(
        request.GET.get('page')
    )

    # ==================================================
    # CONTEXTE TRANSMIS AU TEMPLATE
    # ==================================================

    context = {
        'articles': page_obj,
        'page_obj': page_obj,
        'video_articles': video_articles,
        'statuses': statuses,
        'own_status': own_status,
        'feed_mode': feed_mode,
        'feed_scope': feed_scope,
        'media_type': media_type,
    }

    # ==================================================
    # MODE DÉCOUVERTE PLEIN ÉCRAN
    # ==================================================

    if immersive:
        context['discovery_articles'] = articles
        return render(
            request,
            'accounts/discovery.html',
            context
        )

    # ==================================================
    # RÉPONSE AJAX
    # ==================================================

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':

        html = render_to_string(
            'accounts/_feed_content.html',
            context,
            request=request
        )

        return JsonResponse({
            'ok': True,
            'html': html,
            'scope': feed_scope,
            'media_type': media_type,
            'page': page_obj.number,
        })

    # ==================================================
    # CHARGEMENT NORMAL DE LA PAGE
    # ==================================================

    return render(
        request,
        'accounts/accueil.html',
        context
    )

# ==========================================================
# FIL DÉCOUVERTE PLEIN ÉCRAN
# ==========================================================

def discovery_view(request):
    return home_view(request, immersive=True)

@login_required
@active_account_required
@require_POST
def toggle_follow(request, username):
    """Abonne ou désabonne l'utilisateur connecté d'un autre compte."""

    target = get_object_or_404(
        User,
        username=username,
        is_active=True
    )

    is_ajax = (
        request.headers.get('x-requested-with') == 'XMLHttpRequest'
    )

    # Empêcher l'utilisateur de s'abonner à son propre compte.
    if target.pk == request.user.pk:

        error_message = "Tu ne peux pas t'abonner à ton propre compte."

        if is_ajax:
            return JsonResponse({
                'ok': False,
                'error': error_message,
            }, status=403)

        return HttpResponseForbidden(error_message)

    # Rechercher une relation d'abonnement existante.
    relation = Follow.objects.filter(
        follower=request.user,
        followed=target
    ).first()

    if relation:
        # La relation existe : on désabonne l'utilisateur.
        relation.delete()

        following = False
        message = f"Tu ne suis plus {target.username}."

    else:
        # La relation n'existe pas : on crée l'abonnement.
        Follow.objects.create(
            follower=request.user,
            followed=target
        )

        # Conserver la notification existante.
        notify(
            target,
            request.user,
            'follow',
            f"{request.user.username} s'est abonné à ton profil."
        )

        following = True
        message = f"Tu suis maintenant {target.username}."

    # Réponse JSON pour la navigation AJAX.
    if is_ajax:
        return JsonResponse({
            'ok': True,
            'following': following,
            'username': target.username,
            'message': message,
        })

    # Fonctionnement classique conservé sans AJAX.
    messages.success(request, message)

    fallback = reverse(
        'public_profile',
        kwargs={'username': target.username}
    )

    return redirect(
        safe_return_url(request, fallback=fallback)
    )

@login_required
@active_account_required
@require_POST
def update_feed_mode(request):
    """Enregistre le mode de fil choisi par l'utilisateur."""

    mode = request.POST.get('feed_mode', '').strip()

    allowed_modes = {'personalized', 'recent'}

    if mode not in allowed_modes:
        return JsonResponse({
            'ok': False,
            'error': 'Mode de fil invalide.'
        }, status=400)

    preference, _ = FeedPreference.objects.get_or_create(
        user=request.user,
        defaults={'feed_mode': 'personalized'}
    )

    if preference.feed_mode != mode:
        preference.feed_mode = mode
        preference.save(update_fields=['feed_mode', 'updated_at'])

    return JsonResponse({
        'ok': True,
        'feed_mode': preference.feed_mode
    })

# ==========================================================
# INSCRIPTION SANS FORMULAIRE DJANGO
# ==========================================================

def register_view(request):

    if request.method == 'POST':

        # Récupération des informations envoyées par le formulaire HTML.
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        password_confirm = request.POST.get('password_confirm', '')

        # Vérification des champs obligatoires.
        if not username or not email or not password:
            messages.error(request, "Tous les champs sont obligatoires.")

        elif password != password_confirm:
            messages.error(request, "Les mots de passe ne correspondent pas.")

        elif len(password) < 8:
            messages.error(request, "Le mot de passe doit contenir au moins 8 caractères.")

        elif User.objects.filter(username__iexact=username).exists():
            messages.error(request, "Ce nom d'utilisateur est déjà utilisé.")

        elif User.objects.filter(email__iexact=email).exists():
            messages.error(request, "Cette adresse e-mail est déjà utilisée.")

        else:
            # Création sécurisée du compte avec hachage du mot de passe.
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password
            )

            # Création du profil associé.
            Profile.objects.get_or_create(user=user)

            # Connexion automatique après inscription.
            login(request, user)

            return redirect('accueil')

    return render(request, 'accounts/register.html')


# ==========================================================
# CONNEXION SANS AUTHENTICATIONFORM
# ==========================================================

def login_view(request):

    if request.method == 'POST':

        # Récupération des identifiants.
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        # Vérification des identifiants par Django.
        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:

            # Vérification d'une éventuelle suspension.
            Profile.objects.get_or_create(user=user)

            if user.is_staff and user.is_superuser:

                messages.error(
                    request,
                    "Utilise l'accès réservé pour te connecter à l'espace administratif."
                )

            elif user.profile.is_suspended:

                messages.error(
                    request,
                    "Votre compte est temporairement suspendu."
                )

            else:

                login(request, user)
                return redirect('accueil')

        else:
            messages.error(request, "Nom d'utilisateur ou mot de passe incorrect.")

    return render(request, 'accounts/login.html')


# ==========================================================
# MOT DE PASSE OUBLIÉ : ENVOI DU LIEN DE RÉINITIALISATION
# ==========================================================

def password_reset_request(request):

    # Récupération de la configuration générale du site.
    config, created = SiteSetting.objects.get_or_create(
        singleton_key=True
    )

    # Bloque la récupération si elle est désactivée.
    if not config.password_recovery_enabled:
        return render(
            request,
            'accounts/password_reset_form.html',
            {'recovery_enabled': False}
        )
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        user = User.objects.filter(email__iexact=email, is_active=True).exclude(email='').first()

        # Ne révèle jamais si une adresse possède ou non un compte.
        if user and user.email:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            reset_path = reverse(
                'password_reset_confirm',
                kwargs={'uidb64': uid, 'token': token}
            )
            reset_url = request.build_absolute_uri(reset_path)
            email_body = (
                f"Bonjour {user.username},\n\n"
                "Une demande de réinitialisation du mot de passe de votre compte "
                "Brigi + Chat a été effectuée.\n\n"
                f"Pour choisir un nouveau mot de passe, ouvrez ce lien :\n{reset_url}\n\n"
                "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message."
            )
            try:
                send_mail(
                    subject='Réinitialisation du mot de passe — Brigi + Chat',
                    message=email_body,
                    from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', None),
                    recipient_list=[user.email],
                    fail_silently=False
                )
            except Exception:
                # Les détails techniques restent dans les journaux, jamais dans la page.
                logger.exception('Échec de l’envoi du lien de réinitialisation.')

        return redirect('password_reset_done')

        return render(request, 'accounts/password_reset_form.html', {'recovery_enabled': True})


def password_reset_done(request):
    return render(request, 'accounts/password_reset_done.html')


def password_reset_confirm(request, uidb64, token):
    user = None
    try:
        user_id = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=user_id, is_active=True)
    except (TypeError, ValueError, OverflowError, UnicodeDecodeError, User.DoesNotExist):
        user = None

    token_valid = bool(user and default_token_generator.check_token(user, token))
    if not token_valid:
        return render(request, 'accounts/password_reset_confirm.html', {
            'valid_link': False
        })

    if request.method == 'POST':
        password1 = request.POST.get('password1', '')
        password2 = request.POST.get('password2', '')

        if not password1 or password1 != password2:
            messages.error(request, 'Les deux mots de passe doivent être identiques.')
        else:
            try:
                password_validation.validate_password(password1, user)
            except ValidationError as error:
                for message in error.messages:
                    messages.error(request, message)
            else:
                user.set_password(password1)
                user.save(update_fields=['password'])
                return redirect('password_reset_complete')

    return render(request, 'accounts/password_reset_confirm.html', {
        'valid_link': True
    })


def password_reset_complete(request):
    return render(request, 'accounts/password_reset_complete.html')


# ==========================================================
# MODIFIER SON MOT DE PASSE DEPUIS UNE SESSION CONNECTÉE
# ==========================================================

@login_required
@active_account_required
def password_change(request):
    if request.method == 'POST':
        old_password = request.POST.get('old_password', '')
        password1 = request.POST.get('password1', '')
        password2 = request.POST.get('password2', '')

        if not request.user.check_password(old_password):
            messages.error(request, 'Le mot de passe actuel est incorrect.')
        elif not password1 or password1 != password2:
            messages.error(request, 'Les deux nouveaux mots de passe doivent être identiques.')
        elif password1 == old_password:
            messages.error(request, 'Le nouveau mot de passe doit être différent de l’ancien.')
        else:
            try:
                password_validation.validate_password(password1, request.user)
            except ValidationError as error:
                for message in error.messages:
                    messages.error(request, message)
            else:
                request.user.set_password(password1)
                request.user.save(update_fields=['password'])
                update_session_auth_hash(request, request.user)
                messages.success(request, 'Votre mot de passe a été modifié.')
                return redirect('password_change')

    return render(request, 'accounts/password_change.html')


# ==========================================================
# DÉCONNEXION
# ==========================================================

@login_required
@require_POST
def logout_view(request):

    was_admin = user_is_admin(request.user)

    logout(request)

    if was_admin:
        return redirect('admin_login')

    return redirect('login')


# ==========================================================
# EXTRACTION AUTOMATIQUE DES HASHTAGS
# ==========================================================

def extract_article_hashtags(article):
    """
    Détecte les hashtags présents dans le titre et le contenu,
    puis les enregistre et les associe à la publication.
    """

    text = f"{article.title} {article.content}"

    # Détecte les hashtags contenant des lettres, chiffres
    # ou caractères Unicode, y compris les accents.
    matches = re.findall(
        r'(?<!\w)#([\w]{1,100})',
        text,
        flags=re.UNICODE
    )

    # Normalise les hashtags et supprime les doublons.
    hashtag_names = {
        match.casefold()
        for match in matches
    }

    for name in hashtag_names:

        hashtag, _ = Hashtag.objects.get_or_create(
            name=name
        )

        ArticleHashtag.objects.get_or_create(
            article=article,
            hashtag=hashtag
        )



def validate_article_media_uploads(images, video):
    """Valide les médias envoyés pendant la modification d'une publication."""
    if images and video:
        return "Choisis jusqu'à quatre images ou une vidéo, pas les deux."
    if len(images) > MAX_IMAGES_PER_ARTICLE:
        return "Tu peux ajouter quatre images au maximum."
    if images and sum(image.size for image in images) > MAX_IMAGE_TOTAL_SIZE:
        return "La taille cumulée des images ne doit pas dépasser 8 Mo."

    for image in images:
        extension = ('.' + image.name.rsplit('.', 1)[-1].lower()) if '.' in image.name else ''
        expected_format = ALLOWED_IMAGE_FORMATS.get(extension)
        if not expected_format:
            return "Format d'image non autorisé. Utilise JPG, JPEG, PNG ou WebP."
        try:
            image.seek(0)
            with PILImage.open(image) as opened_image:
                if opened_image.format != expected_format:
                    return "Le contenu d'un fichier ne correspond pas à son extension."
                if opened_image.width * opened_image.height > 40_000_000:
                    return "Les dimensions d'une image sont trop importantes."
                opened_image.verify()
        except (UnidentifiedImageError, OSError, ValueError, SyntaxError, PILImage.DecompressionBombError):
            return "Un fichier image est invalide ou endommagé."
        finally:
            image.seek(0)

    if video:
        extension = ('.' + video.name.rsplit('.', 1)[-1].lower()) if '.' in video.name else ''
        if video.size > MAX_VIDEO_SIZE:
            return "La vidéo ne doit pas dépasser 50 Mo."
        if extension not in ALLOWED_VIDEO_EXTENSIONS:
            return "Format vidéo non autorisé. Utilise MP4, WebM ou MOV."
        video.seek(0)
        header = video.read(12)
        video.seek(0)
        if extension == '.webm':
            valid_signature = header.startswith(b'\x1A\x45\xDF\xA3')
        else:
            valid_signature = len(header) >= 12 and header[4:8] == b'ftyp'
        if not valid_signature:
            return "Le fichier vidéo semble invalide ou ne correspond pas à son extension."
    return None


def queue_article_media_cleanup(article):
    """Retire les références en base et renvoie les fichiers à supprimer après commit."""
    files_to_delete = []
    for field_file in (article.image, article.video):
        if field_file and field_file.name:
            files_to_delete.append((field_file.storage, field_file.name))
    for gallery_image in article.gallery_images.all():
        if gallery_image.image and gallery_image.image.name:
            files_to_delete.append((gallery_image.image.storage, gallery_image.image.name))
    return files_to_delete


def delete_stored_files(files_to_delete):
    for storage, name in files_to_delete:
        try:
            storage.delete(name)
        except Exception:
            logger.exception("Impossible de supprimer un ancien média : %s", name)


# ==========================================================
# MODIFIER UNE PUBLICATION — SEUL SON AUTEUR EST AUTORISÉ
# ==========================================================

@login_required
@active_account_required
def edit_article(request, article_id):
    article = get_object_or_404(
        Article.objects.prefetch_related('gallery_images'),
        id=article_id,
        author=request.user,
        is_blocked=False
    )

    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        content = request.POST.get('content', '').strip()

        visibility = request.POST.get('visibility', article.visibility).strip()
        allow_download = request.POST.get('allow_download') == 'on'
        allow_repost = request.POST.get('allow_repost') == 'on'
        images = request.FILES.getlist('image')
        video = request.FILES.get('video')
        remove_media = request.POST.get('remove_media') == 'on'

        validation_error = None
        if len(title) > 200:
            validation_error = "Le titre ne peut pas dépasser 200 caractères."
        elif len(content) > MAX_ARTICLE_TEXT_LENGTH:
            validation_error = "Le texte ne peut pas dépasser 2 000 caractères."
        elif visibility not in {'public', 'private'}:
            validation_error = "Choisis une visibilité valide."
        else:
            validation_error = validate_article_media_uploads(images, video)

        has_existing_media = bool(
            article.image or article.video or article.gallery_images.exists()
        )
        will_have_media = bool(images or video) or (has_existing_media and not remove_media)
        if not validation_error and not title and not content and not will_have_media:
            validation_error = "Une publication ne peut pas être entièrement vide."

        if validation_error:
            messages.error(request, validation_error)
        else:
            old_files = []
            with transaction.atomic():
                article.title = title or 'Publication'
                article.content = content
                article.visibility = visibility
                article.allow_download = allow_download
                article.allow_repost = allow_repost

                # Un nouveau média remplace l'ancien. Sans nouveau fichier,
                # les médias existants sont conservés sauf demande explicite.
                if images or video or remove_media:
                    old_files = queue_article_media_cleanup(article)
                    article.image = None
                    article.video = video if video else None
                    article.gallery_images.all().delete()

                    if images:
                        article.video = None
                        for position, uploaded_image in enumerate(images):
                            ArticleImage.objects.create(
                                article=article,
                                image=uploaded_image,
                                position=position
                            )
                    article.save()
                else:
                    article.save()

                extract_article_hashtags(article)
                if old_files:
                    transaction.on_commit(lambda files=old_files: delete_stored_files(files))

            messages.success(request, "Ta publication a été modifiée.")
            return redirect('article_detail', article_id=article.id)

    return render(request, 'accounts/create_article.html', {'article': article})


# ==========================================================
# SUPPRIMER UNE PUBLICATION — SEUL SON AUTEUR EST AUTORISÉ
# ==========================================================

@login_required
@active_account_required
@require_POST
def delete_article(request, article_id):
    article = get_object_or_404(
        Article.objects.prefetch_related('gallery_images'),
        id=article_id,
        author=request.user
    )
    old_files = queue_article_media_cleanup(article)
    with transaction.atomic():
        article.delete()
        transaction.on_commit(lambda files=old_files: delete_stored_files(files))

    messages.success(request, "Ta publication a été supprimée.")
    return redirect('accueil')


# ==========================================================
# PUBLICATION D'UN ARTICLE, D'UNE PHOTO OU D'UNE VIDÉO
# ==========================================================

@login_required
def create_article(request):

    if user_is_suspended(request.user):
        return HttpResponseForbidden("Votre compte est suspendu.")

    if request.method == 'POST':

        title = request.POST.get('title', '').strip()
        content = request.POST.get('content', '').strip()
        images = request.FILES.getlist('image')
        video = request.FILES.get('video')

        allow_download = request.POST.get('allow_download') == 'on'
        allow_repost = request.POST.get('allow_repost') == 'on'
        visibility = request.POST.get('visibility', 'public').strip()

        validation_error = None
        if visibility not in {'public', 'private'}:
            validation_error = "Choisis une visibilité valide."

        # Le titre et le texte ont des limites contrôlées côté serveur.
        if len(title) > 200:
            validation_error = "Le titre ne peut pas dépasser 200 caractères."
        elif len(content) > MAX_ARTICLE_TEXT_LENGTH:
            validation_error = "Le texte ne peut pas dépasser 2 000 caractères."

        # Une publication entièrement vide est refusée.
        elif not title and not content and not images and not video:
            validation_error = "Votre publication est vide."

        # Les images et la vidéo restent deux modes de média distincts.
        elif images and video:
            validation_error = "Choisissez jusqu'à quatre images ou une vidéo, pas les deux."

        elif len(images) > MAX_IMAGES_PER_ARTICLE:
            validation_error = "Vous pouvez ajouter quatre images au maximum."

        elif images and sum(image.size for image in images) > MAX_IMAGE_TOTAL_SIZE:
            validation_error = "La taille cumulée des images ne doit pas dépasser 8 Mo."

        # ==================================================
        # CONTRÔLE DE CHAQUE IMAGE
        # ==================================================

        if images and not validation_error:

            for image in images:
                extension = (
                    '.' + image.name.rsplit('.', 1)[-1].lower()
                    if '.' in image.name else ''
                )

                expected_format = ALLOWED_IMAGE_FORMATS.get(extension)

                if not expected_format:
                    validation_error = (
                        "Format d'image non autorisé. "
                        "Utilisez JPG, JPEG, PNG ou WebP."
                    )
                    break

                try:
                    image.seek(0)

                    with PILImage.open(image) as opened_image:
                        if opened_image.format != expected_format:
                            validation_error = (
                                "Le contenu d'un fichier ne correspond pas à son extension."
                            )
                        elif opened_image.width * opened_image.height > 40_000_000:
                            validation_error = (
                                "Les dimensions d'une image sont trop importantes."
                            )
                        else:
                            opened_image.verify()

                except (
                    UnidentifiedImageError,
                    OSError,
                    ValueError,
                    SyntaxError,
                    PILImage.DecompressionBombError
                ):
                    validation_error = "Un fichier image est invalide ou endommagé."

                finally:
                    image.seek(0)

                if validation_error:
                    break

        # ==================================================
        # CONTRÔLE DE LA VIDÉO (FONCTIONNALITÉ CONSERVÉE)
        # ==================================================

        if video and not validation_error:

            extension = (
                '.' + video.name.rsplit('.', 1)[-1].lower()
                if '.' in video.name else ''
            )

            if video.size > MAX_VIDEO_SIZE:
                validation_error = "La vidéo ne doit pas dépasser 50 Mo."

            elif extension not in ALLOWED_VIDEO_EXTENSIONS:
                validation_error = (
                    "Format vidéo non autorisé. Utilisez MP4, WebM ou MOV."
                )

            else:
                video.seek(0)
                header = video.read(12)
                video.seek(0)

                if extension == '.webm':
                    valid_signature = header.startswith(b'\x1A\x45\xDF\xA3')
                else:
                    valid_signature = (
                        len(header) >= 12
                        and header[4:8] == b'ftyp'
                    )

                if not valid_signature:
                    validation_error = (
                        "Le fichier vidéo semble invalide ou ne correspond pas à son extension."
                    )

        # ==================================================
        # ENREGISTREMENT DE LA PUBLICATION ET DE SA GALERIE
        # ==================================================

        if validation_error:
            messages.error(request, validation_error)

        else:
            with transaction.atomic():
                article = Article.objects.create(
                    author=request.user,
                    title=title or "Publication",
                    content=content,
                    image=None,
                    video=video,
                    allow_download=allow_download,
                    allow_repost=allow_repost,
                    visibility=visibility,
                    is_published=True
                )

                for position, uploaded_image in enumerate(images):
                    ArticleImage.objects.create(
                        article=article,
                        image=uploaded_image,
                        position=position
                    )

                extract_article_hashtags(article)

                # ==================================================
                # NOTIFIER LES ABONNÉS LORS D'UNE PUBLICATION PUBLIQUE
                # ==================================================

                if visibility == 'public':

                    # Récupérer les identifiants des abonnés actifs.
                    follower_ids = Follow.objects.filter(
                        followed=request.user,
                        follower__is_active=True
                    ).values_list(
                        'follower_id',
                        flat=True
                    )

                    # Créer une notification pour chaque abonné.
                    Notification.objects.bulk_create(
                        [
                            Notification(
                                recipient_id=follower_id,
                                actor=request.user,
                                article=article,
                                notification_type='new_article',
                                message=(
                                    f"{request.user.username} "
                                    "a publié une nouvelle publication."
                                )
                            )
                            for follower_id in follower_ids
                        ],
                        batch_size=500
                    )

            messages.success(request, "Publication créée avec succès.")
            return redirect('accueil')

    return render(request, 'accounts/create_article.html', {'article': None})

# ==========================================================
# DÉTAIL D'UNE PUBLICATION
# ==========================================================

def article_detail(request, article_id):

    # Récupération d'une publication accessible au public.
    article = get_visible_article(
        request,
        article_id,
        queryset=Article.objects.prefetch_related('gallery_images')
    )

    # Une consultation n'est enregistrée qu'à l'ouverture de la page.
    if request.method == 'GET':
        if request.user.is_authenticated:
            ArticleView.objects.get_or_create(
                article=article,
                user=request.user
            )
        else:
            # Crée une session anonyme si le navigateur n'en possède pas.
            if not request.session.session_key:
                request.session.create()

            ArticleView.objects.get_or_create(
                article=article,
                session_key=request.session.session_key,
                user=None
            )

    # Seuls les commentaires principaux sont chargés au départ.
    comments = article.comments.filter(
        parent__isnull=True
    ).select_related(
        'user'
    ).order_by('created_at', 'id')

    # Données affichées sur la page de détail.
    is_liked = False
    if request.user.is_authenticated:
        is_liked = Like.objects.filter(
            article=article,
            user=request.user
        ).exists()

    liked_comment_ids = []
    if request.user.is_authenticated:
        liked_comment_ids = list(
            CommentLike.objects.filter(
                comment__article=article,
                user=request.user
            ).values_list('comment_id', flat=True)
        )

    return render(request, 'accounts/article_details.html', {
        'article': article,
        'comments': comments,
        'total_views': ArticleView.objects.filter(article=article).count(),
        'is_liked': is_liked,
        'liked_comment_ids': liked_comment_ids,
    })


def comment_list_json(request, article, focus_comment_id=None):
    # Renvoie uniquement la liste actualisée des commentaires pour AJAX.
    comments = article.comments.filter(
        parent__isnull=True
    ).select_related('user').order_by('created_at', 'id')

    liked_comment_ids = []
    if request.user.is_authenticated:
        liked_comment_ids = list(
            CommentLike.objects.filter(
                comment__article=article,
                user=request.user
            ).values_list('comment_id', flat=True)
        )

    html = render_to_string(
        'accounts/comment_list.html',
        {
            'comments': comments,
            'liked_comment_ids': liked_comment_ids,
        },
        request=request
    )
    return JsonResponse({
        'html': html,
        'count': article.comments.count(),
        'focus_comment_id': focus_comment_id,
    })


# ==========================================================
# CHARGER LES COMMENTAIRES D'UNE PUBLICATION EN AJAX
# ==========================================================

@require_GET
def load_article_comments(request, article_id):

    # Récupération d'une publication accessible au public.
    article = get_visible_article(request, article_id)

    # Les visiteurs peuvent consulter les commentaires.
    # Seuls les utilisateurs connectés peuvent interagir.
    return comment_list_json(request, article)


# ==========================================================
# AJOUTER UN COMMENTAIRE
# ==========================================================

@login_required
@require_POST
def add_comment(request, article_id):

    # Récupération de la publication accessible à l'utilisateur.
    article = get_visible_article(request, article_id)

    # Vérification de la suspension.
    if user_is_suspended(request.user):
        error_message = "Compte suspendu."

        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse(
                {'success': False, 'error': error_message},
                status=403
            )

        return HttpResponseForbidden(error_message)

    # Récupération du texte.
    content = request.POST.get('content', '').strip()

    # Refus des commentaires vides.
    if not content:
        error_message = "Le commentaire ne peut pas être vide."

        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse(
                {'success': False, 'error': error_message},
                status=400
            )

        messages.error(request, error_message)
        return redirect(
            reverse('article_detail', args=[article.id]) + '#comments'
        )

    # Vérification de la longueur maximale.
    if len(content) > 1000:
        error_message = (
            "Un commentaire ne peut pas dépasser 1 000 caractères."
        )

        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse(
                {'success': False, 'error': error_message},
                status=400
            )

        messages.error(request, error_message)
        return redirect(
            reverse('article_detail', args=[article.id]) + '#comments'
        )

    # Création protégée contre les ajouts simultanés.
    with transaction.atomic():

        # Verrouille la publication pendant la vérification.
        article_locked = Article.objects.select_for_update().get(
            pk=article.pk
        )

        # Compte les commentaires et toutes leurs réponses.
        total_comments = article_locked.comments.count()

        # Refuse tout nouvel ajout lorsque la limite est atteinte.
        if total_comments >= 500:
            error_message = (
                "Cette publication a atteint sa limite de "
                "500 commentaires et réponses."
            )

            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse(
                    {'success': False, 'error': error_message},
                    status=400
                )

            messages.error(request, error_message)
            return redirect(
                reverse('article_detail', args=[article.id]) + '#comments'
            )

        # Crée le commentaire.
        comment = Comment.objects.create(
            article=article_locked,
            user=request.user,
            content=content
        )

    # Notification de l'auteur de la publication.
    notify(
        article.author,
        request.user,
        'comment',
        f"{request.user.username} a commenté votre publication.",
        article,
        comment
    )

    # Réponse AJAX avec la liste actualisée.
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return comment_list_json(
            request, article, comment.id
        )

    # Redirection vers le commentaire créé.
    destination = reverse('article_detail', args=[article.id])
    destination += f'#comment-{comment.id}'

    return redirect(destination)


# ==========================================================
# RÉPONDRE À UN COMMENTAIRE OU À UNE AUTRE RÉPONSE
# ==========================================================

@login_required
@active_account_required
@require_POST
def reply_comment(request, comment_id):

    # Récupération du commentaire parent.
    parent = get_object_or_404(
        Comment.objects.select_related('article', 'user'),
        id=comment_id,
        article__is_published=True,
        article__is_blocked=False
    )

    # Vérification de la visibilité de la publication.
    if not article_is_visible_to_user(parent.article, request.user):
        raise Http404("Commentaire introuvable.")

    # Récupération du texte.
    content = request.POST.get('content', '').strip()

    # Refus des réponses vides.
    if not content:
        error_message = "La réponse ne peut pas être vide."

        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse(
                {'success': False, 'error': error_message},
                status=400
            )

        messages.error(request, error_message)
        return redirect(
            reverse('article_detail', args=[parent.article.id])
            + f'#comment-{parent.id}'
        )

    # Vérification de la longueur maximale.
    if len(content) > 1000:
        error_message = (
            "Une réponse ne peut pas dépasser 1 000 caractères."
        )

        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse(
                {'success': False, 'error': error_message},
                status=400
            )

        messages.error(request, error_message)
        return redirect(
            reverse('article_detail', args=[parent.article.id])
            + f'#comment-{parent.id}'
        )

    # Création protégée contre les ajouts simultanés.
    with transaction.atomic():

        # Verrouille la publication pendant la vérification.
        article_locked = Article.objects.select_for_update().get(
            pk=parent.article_id
        )

        # Compte les commentaires et toutes leurs réponses.
        total_comments = article_locked.comments.count()

        # Refuse tout nouvel ajout lorsque la limite est atteinte.
        if total_comments >= 500:
            error_message = (
                "Cette publication a atteint sa limite de "
                "500 commentaires et réponses."
            )

            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse(
                    {'success': False, 'error': error_message},
                    status=400
                )

            messages.error(request, error_message)
            return redirect(
                reverse('article_detail', args=[parent.article.id])
                + '#comments'
            )

        # Création de la réponse avec son commentaire parent.
        reply = Comment.objects.create(
            article=article_locked,
            user=request.user,
            parent=parent,
            content=content
        )

    # Notification de l'auteur du commentaire parent.
    notify(
        parent.user,
        request.user,
        'reply',
        f"{request.user.username} a répondu à votre commentaire.",
        parent.article,
        reply
    )

    # Réponse AJAX avec la liste actualisée.
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return comment_list_json(
            request,
            parent.article,
            reply.id
        )

    # Redirection vers la réponse créée.
    destination = reverse(
        'article_detail',
        args=[parent.article.id]
    )
    destination += f'#comment-{reply.id}'

    return redirect(destination)


# ==========================================================
# AIMER OU NE PLUS AIMER UNE PUBLICATION
# ==========================================================

@login_required
@active_account_required
@require_POST
def toggle_like(request, article_id):

    article = get_visible_article(request, article_id)

    like = Like.objects.filter(
        article=article,
        user=request.user
    ).first()

    if like:
        like.delete()
        liked = False

    else:
        Like.objects.create(
            article=article,
            user=request.user
        )

        liked = True

        notify(
            article.author,
            request.user,
            'like',
            f"{request.user.username} aime votre publication.",
            article
        )

    # Nombre actuel de J'aime.
    total_likes = article.likes.count()

    # Réponse AJAX : aucune actualisation de la page.
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({
            'ok': True,
            'liked': liked,
            'total_likes': total_likes,
        })

    # Conservation du comportement classique sans JavaScript.
    next_url = request.POST.get('next', '')

    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure()
    ):
        return redirect(next_url)

    return redirect('article_detail', article_id=article.id)


# ==========================================================
# AIMER OU NE PLUS AIMER UN COMMENTAIRE
# ==========================================================

@login_required
@active_account_required
@require_POST
def toggle_comment_like(request, comment_id):

    comment = get_object_or_404(
        Comment.objects.select_related('article'),
        id=comment_id,
        article__is_published=True,
        article__is_blocked=False
    )
    if not article_is_visible_to_user(comment.article, request.user):
        raise Http404("Commentaire introuvable.")

    like = CommentLike.objects.filter(
        comment=comment,
        user=request.user
    ).first()

    if like:
        like.delete()

    else:
        CommentLike.objects.create(
            comment=comment,
            user=request.user
        )

        notify(
            comment.user,
            request.user,
            'comment_like',
            f"{request.user.username} aime votre commentaire.",
            comment.article,
            comment
        )

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return comment_list_json(request, comment.article, comment.id)

    destination = reverse('article_detail', args=[comment.article.id])
    return redirect(f'{destination}#comment-{comment.id}')


# ==========================================================
# PARTAGER UNE PUBLICATION
# ==========================================================

@login_required
@active_account_required
@require_POST
def share_article(request, article_id):

    article = get_visible_article(request, article_id)

    # Vérifie si la requête provient de JavaScript.
    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"

    # Vérifie les autorisations de partage.
    if article.visibility != "public" or not article.allow_repost:

        message = "Le partage de cette publication n'est pas autorisé."

        if is_ajax:
            return JsonResponse({
                "success": False,
                "message": message
            }, status=403)

        return HttpResponseForbidden(message)

    # Évite les doublons de partage.
    share, created = Share.objects.get_or_create(
        article=article,
        user=request.user
    )

    # Réponse AJAX sans rechargement de page.
    if is_ajax:
        return JsonResponse({
            "success": True,
            "created": created,
            "total_shares": Share.objects.filter(article=article).count(),
            "message": (
                "Publication partagée."
                if created
                else "Publication déjà partagée."
            )
        })

    # Comportement classique sans JavaScript.
    messages.success(request, "Publication partagée.")

    return redirect("article_detail", article_id=article.id)


# ==========================================================
# FONCTION UTILITAIRE : SERVIR UN FICHIER DE MANIÈRE CONTRÔLÉE
# ==========================================================
# Cette fonction permet de transmettre un fichier au navigateur
# sans révéler directement son URL de stockage.
#
# as_attachment=False : affichage du fichier dans le navigateur.
# as_attachment=True  : téléchargement du fichier.
# ==========================================================

def serve_protected_file(file_field, as_attachment=False):

    # Vérifie que le champ contient bien un fichier.
    if not file_field:
        raise Http404("Fichier introuvable.")

    try:
        # Ouvre le fichier en lecture binaire.
        file_field.open('rb')

        # Détermine le type MIME à partir de l'extension.
        content_type, _ = mimetypes.guess_type(file_field.name)

        # Récupère uniquement le nom du fichier, sans son chemin.
        filename = file_field.name.replace('\\', '/').rsplit('/', 1)[-1]

        # Construit une réponse contrôlée.
        response = FileResponse(
            file_field,
            as_attachment=as_attachment,
            filename=filename,
            content_type=content_type or 'application/octet-stream'
        )

        # Empêche le navigateur de deviner un autre type de fichier.
        response['X-Content-Type-Options'] = 'nosniff'

        # Évite de conserver durablement une copie dans le cache.
        response['Cache-Control'] = 'private, no-store'

        return response

    except (FileNotFoundError, OSError, ValueError):
        raise Http404("Le fichier demandé est introuvable.")


# ==========================================================
# AFFICHER L'IMAGE D'UNE PUBLICATION
# ==========================================================
# L'image est affichable si la publication est publiée
# et n'a pas été bloquée par l'administration.
# Cette vue ne donne pas le droit de télécharger l'original
# par le bouton officiel.
# ==========================================================

def article_image(request, article_id):

    article = get_visible_article(request, article_id)

    # Vérifie que la publication possède une image.
    if not article.image:
        raise Http404("Cette publication ne possède pas d'image.")

    return serve_protected_file(
        article.image,
        as_attachment=False
    )

def article_gallery_image(request, article_id, image_id):

    article = get_visible_article(request, article_id)

    gallery_image = get_object_or_404(
        ArticleImage,
        id=image_id,
        article=article
    )

    return serve_protected_file(
        gallery_image.image,
        as_attachment=False
    )


# ==========================================================
# LECTURE VIDÉO PROTÉGÉE AVEC HTTP RANGE
# ==========================================================

def article_video(request, article_id):
    if request.method not in ('GET', 'HEAD'):
        return HttpResponse(status=405)

    article = get_visible_article(request, article_id)

    if not article.video:
        raise Http404("Aucune vidéo disponible.")

    video = article.video

    try:
        video.open('rb')
        file_handle = video.file
        file_size = video.size
    except (FileNotFoundError, OSError, ValueError):
        raise Http404("Vidéo introuvable.")

    content_type, _ = mimetypes.guess_type(video.name)
    content_type = content_type or 'application/octet-stream'

    # Réponse commune : le navigateur peut demander des portions du fichier.
    range_header = request.headers.get('Range')

    if not range_header:
        if request.method == 'HEAD':
            file_handle.close()
            response = HttpResponse(content_type=content_type)
            response['Content-Length'] = str(file_size)
        else:
            response = FileResponse(
                file_handle,
                content_type=content_type,
                as_attachment=False
            )
            response['Content-Length'] = str(file_size)

        response['Accept-Ranges'] = 'bytes'
        response['X-Content-Type-Options'] = 'nosniff'
        response['Cache-Control'] = 'private, no-store'
        return response

    # On prend en charge une seule plage d'octets.
    match = re.fullmatch(r'bytes=(\d*)-(\d*)', range_header.strip())

    if not match or file_size == 0:
        file_handle.close()
        response = HttpResponse(status=416)
        response['Content-Range'] = f'bytes */{file_size}'
        response['Accept-Ranges'] = 'bytes'
        return response

    start_text, end_text = match.groups()

    try:
        if start_text:
            start = int(start_text)
            end = int(end_text) if end_text else file_size - 1
        else:
            # Exemple : bytes=-500 signifie les 500 derniers octets.
            suffix_length = int(end_text)
            if suffix_length <= 0:
                raise ValueError
            start = max(file_size - suffix_length, 0)
            end = file_size - 1

        if start >= file_size or start < 0 or end < start:
            raise ValueError

        end = min(end, file_size - 1)

    except (ValueError, TypeError):
        file_handle.close()
        response = HttpResponse(status=416)
        response['Content-Range'] = f'bytes */{file_size}'
        response['Accept-Ranges'] = 'bytes'
        return response

    content_length = end - start + 1

    if request.method == 'HEAD':
        file_handle.close()
        response = HttpResponse(status=206, content_type=content_type)
    else:
        file_handle.seek(start)

        def file_iterator(handle, remaining, chunk_size=64 * 1024):
            try:
                while remaining > 0:
                    chunk = handle.read(min(chunk_size, remaining))
                    if not chunk:
                        break
                    remaining -= len(chunk)
                    yield chunk
            finally:
                handle.close()

        response = StreamingHttpResponse(
            file_iterator(file_handle, content_length),
            status=206,
            content_type=content_type
        )

    response['Content-Length'] = str(content_length)
    response['Content-Range'] = f'bytes {start}-{end}/{file_size}'
    response['Accept-Ranges'] = 'bytes'
    response['X-Content-Type-Options'] = 'nosniff'
    response['Cache-Control'] = 'private, no-store'

    return response

def download_article_gallery_image(request, article_id, image_id):

    article = get_visible_article(request, article_id)

    is_owner = (
        request.user.is_authenticated
        and request.user.pk == article.author_id
    )

    if not article.allow_download and not is_owner:
        return HttpResponseForbidden("Téléchargement interdit par l'auteur.")

    gallery_image = get_object_or_404(
        ArticleImage,
        id=image_id,
        article=article
    )

    return serve_protected_file(
        gallery_image.image,
        as_attachment=True
    )


# ==========================================================
# TÉLÉCHARGER L'IMAGE OU LA VIDÉO D'UNE PUBLICATION
# ==========================================================
# L'auteur conserve toujours l'accès à son propre fichier.
# Les autres visiteurs peuvent télécharger uniquement
# si l'auteur a activé allow_download.
# ==========================================================

def download_article_media(request, article_id):

    article = get_visible_article(request, article_id)

    # Détermine si la personne qui demande le fichier est l'auteur.
    is_owner = (
        request.user.is_authenticated
        and request.user.pk == article.author_id
    )

    # Refuse le téléchargement aux autres si l'auteur l'a interdit.
    if not article.allow_download and not is_owner:
        return HttpResponseForbidden("Téléchargement interdit par l'auteur.")

    # Récupère l'image ou la vidéo disponible.
    media = article.image or article.video

    if not media:
        raise Http404("Aucun média disponible.")

    return serve_protected_file(
        media,
        as_attachment=True
    )


# ==========================================================
# TÉLÉCHARGER UNE PIÈCE JOINTE D'UN MESSAGE
# ==========================================================

@login_required
@active_account_required
def download_message_attachment(request, message_id):

    # Recherche le message et récupère ses relations utiles.
    message = get_object_or_404(
        Message.objects.select_related(
            'sender',
            'recipient',
            'group'
        ),
        id=message_id
    )
    if message.expires_at and message.expires_at <= timezone.now():
        purge_expired_messages(Message.objects.filter(pk=message.pk))
        raise Http404('Ce message éphémère a expiré.')

    # Vérifie que le message possède une pièce jointe.
    if not message.attachment:
        raise Http404("Cette pièce jointe est introuvable.")

    # Un message masqué par l'utilisateur ne doit plus exposer sa pièce jointe.
    if MessageHiddenForUser.objects.filter(message=message, user=request.user).exists():
        return HttpResponseForbidden("Cette pièce jointe est masquée dans ton historique.")

    # Cas 1 : message privé.
    # Seuls l'expéditeur et le destinataire peuvent télécharger.
    if message.group_id is None and message.recipient_id is not None:

        is_authorized = (
            request.user.pk == message.sender_id
            or request.user.pk == message.recipient_id
        )

        # L'accès aux pièces jointes privées exige aussi une amitié acceptée.
        if is_authorized:
            other_user = (
                message.recipient
                if message.sender_id == request.user.pk
                else message.sender
            )

            is_authorized = users_are_accepted_friends(
                request.user,
                other_user
            )

    # Cas 2 : message de groupe.
    # Seuls les membres du groupe peuvent télécharger.
    elif message.group_id is not None and message.recipient_id is None:

        is_authorized = active_group_membership(
            message.group,
            request.user
        )

    # Cas 3 : message ayant une destination invalide.
    # On refuse l'accès par précaution.
    else:
        is_authorized = False

    # Refuse le téléchargement si l'utilisateur n'est pas autorisé.
    if not is_authorized:
        return HttpResponseForbidden(
            "Vous n'êtes pas autorisé à télécharger cette pièce jointe."
        )

    # Transmet le fichier en téléchargement contrôlé.
    return serve_protected_file(
        message.attachment,
        as_attachment=True
    )


# ==========================================================
# AFFICHER LA PHOTO DE PROFIL D'UN UTILISATEUR
# ==========================================================
# La photo est affichée si le profil est public.
# Pour un profil privé, seul son propriétaire peut la consulter.
# ==========================================================

def profile_photo(request, username):

    profile = get_object_or_404(
        Profile.objects.select_related('user'),
        user__username=username
    )

    # Vérifie si la personne qui consulte est le propriétaire.
    is_owner = (
        request.user.is_authenticated
        and request.user.pk == profile.user_id
    )

    # Protège les photos des profils privés.
    if not profile.is_public and not is_owner:
        return HttpResponseForbidden("Cette photo appartient à un profil privé.")

    if not profile.photo:
        raise Http404("Aucune photo de profil disponible.")

    return serve_protected_file(
        profile.photo,
        as_attachment=False
    )


# ==========================================================
# TÉLÉCHARGER LA PHOTO DE PROFIL D'UN UTILISATEUR
# ==========================================================
# Le propriétaire peut toujours télécharger sa propre photo.
# Les autres utilisateurs doivent être connectés, le profil
# doit être public et l'autorisation de téléchargement active.
# ==========================================================

def download_profile_photo(request, username):

    profile = get_object_or_404(
        Profile.objects.select_related('user'),
        user__username=username
    )

    # Vérifie si la demande vient du propriétaire.
    is_owner = (
        request.user.is_authenticated
        and request.user.pk == profile.user_id
    )

    # Le propriétaire conserve toujours ses propres droits.
    if not is_owner:

        # Les visiteurs non connectés ne peuvent pas télécharger.
        if not request.user.is_authenticated:
            return HttpResponseForbidden(
                "Connectez-vous pour télécharger cette photo."
            )

        # Le profil doit être public.
        if not profile.is_public:
            return HttpResponseForbidden("Ce profil est privé.")

        # Le propriétaire doit avoir autorisé le téléchargement.
        if not profile.allow_photo_download:
            return HttpResponseForbidden(
                "Le propriétaire interdit le téléchargement de sa photo."
            )

    if not profile.photo:
        raise Http404("Aucune photo de profil disponible.")

    return serve_protected_file(
        profile.photo,
        as_attachment=True
    )

# ==========================================================
# MODIFIER SON PROFIL
# ==========================================================

@login_required
@active_account_required
def my_profile(request):

    track_activity(request.user)

    profile, created = Profile.objects.get_or_create(
        user=request.user
    )

    if request.method == 'POST':

        # Récupération et nettoyage des informations du profil.
        bio = request.POST.get('bio', '').strip()
        city = request.POST.get('city', '').strip()
        job = request.POST.get('job', '').strip()
        interests = request.POST.get('interests', '').strip()
        external_link = request.POST.get('external_link', '').strip()

        # Vérification des limites avant tout enregistrement.
        field_limits = {
            'la biographie': (bio, 500),
            'la ville': (city, 200),
            'la profession': (job, 200),
            'les centres d’intérêt': (interests, 200),
            'le lien externe': (external_link, 200),
        }

        for field_label, (field_value, max_length) in field_limits.items():
            if len(field_value) > max_length:
                messages.error(
                    request,
                    f'Le champ {field_label} ne doit pas dépasser {max_length} caractères.'
                )
                return redirect('my_profile')

        # Un lien externe doit être une adresse HTTP ou HTTPS valide.
        if external_link:
            try:
                URLValidator(schemes=['http', 'https'])(external_link)
            except ValidationError:
                messages.error(
                    request,
                    'Le lien externe doit être une URL valide commençant par http:// ou https://.'
                )
                return redirect('my_profile')


    photo = request.FILES.get('photo')

    # Vérifie la nouvelle photo de profil avant toute modification.
    if photo:
        extension = (
            '.' + photo.name.rsplit('.', 1)[-1].lower()
            if '.' in photo.name else ''
        )

        expected_format = ALLOWED_IMAGE_FORMATS.get(extension)

        if not expected_format:
            messages.error(
                request,
                "Format d'image non autorisé. Utilise JPG, JPEG, PNG ou WebP."
            )
            return redirect('my_profile')

        if photo.size > MAX_IMAGE_TOTAL_SIZE:
            messages.error(
                request,
                "La photo de profil ne doit pas dépasser 8 Mo."
            )
            return redirect('my_profile')

        try:
            photo.seek(0)

            with PILImage.open(photo) as opened_image:
                if opened_image.format != expected_format:
                    messages.error(
                        request,
                        "Le contenu du fichier ne correspond pas à son extension."
                    )
                    return redirect('my_profile')

                if opened_image.width * opened_image.height > 40_000_000:
                    messages.error(
                        request,
                        "Les dimensions de la photo sont trop importantes."
                    )
                    return redirect('my_profile')

                opened_image.verify()

        except (
            UnidentifiedImageError,
            OSError,
            ValueError,
            SyntaxError,
            PILImage.DecompressionBombError
        ):
            messages.error(
                request,
                "La photo envoyée est invalide ou endommagée."
            )
            return redirect('my_profile')

        finally:
            photo.seek(0)

        # Paramètres de confidentialité et de téléchargement.
        allow_photo_download = (
            request.POST.get('allow_photo_download') == 'on'
        )
        is_public = request.POST.get('is_public') == 'on'

        # Enregistrement des informations personnelles.
        profile.bio = bio
        profile.city = city
        profile.job = job
        profile.interests = interests
        profile.external_link = external_link

        # Chaque information possède son propre réglage de visibilité.
        profile.show_bio = request.POST.get('show_bio') == 'on'
        profile.show_city = request.POST.get('show_city') == 'on'
        profile.show_job = request.POST.get('show_job') == 'on'
        profile.show_interests = request.POST.get('show_interests') == 'on'
        profile.show_external_link = (
            request.POST.get('show_external_link') == 'on'
        )

        profile.is_public = is_public
        profile.allow_photo_download = allow_photo_download

        # La photo existante est conservée si aucun nouveau fichier n'est envoyé.
        if photo:
            profile.photo = photo

        profile.save()

        messages.success(request, 'Profil mis à jour.')
        return redirect('my_profile')

    return render(request, 'accounts/profile.html', {
        'profile': profile
    })


# ==========================================================
# CHANGER LE THÈME VISUEL
# ==========================================================

@login_required
@active_account_required
@require_POST
def change_theme(request):
    """Enregistre la palette sans recharger la page lorsqu'AJAX est utilisé."""
    profile, _ = Profile.objects.get_or_create(user=request.user)
    allowed_themes = ['glacier', 'abyss', 'nebuleuse', 'pulse']
    theme = request.POST.get('theme', '')

    if theme not in allowed_themes:
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'ok': False, 'error': 'Thème non reconnu.'}, status=400)
        messages.error(request, 'Thème non reconnu.')
        return redirect(request.META.get('HTTP_REFERER', '/'))

    profile.theme = theme
    profile.save(update_fields=['theme'])

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({
            'ok': True,
            'theme': profile.theme,
            'mode': profile.theme_mode,
            'message': 'Palette mise à jour.'
        })

    messages.success(request, 'Votre palette a été modifiée.')
    return redirect(request.META.get('HTTP_REFERER', '/'))


# ==========================================================
# BASCULER ENTRE LE MODE CLAIR ET LE MODE SOMBRE
# ==========================================================

@login_required
@active_account_required
@require_POST
def change_theme_mode(request):
    """Enregistre le mode clair/sombre et répond sans navigation en AJAX."""
    profile, _ = Profile.objects.get_or_create(user=request.user)
    mode = request.POST.get('mode', '')

    if mode not in ['light', 'dark']:
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'ok': False, 'error': 'Mode d’affichage non reconnu.'}, status=400)
        messages.error(request, 'Mode d’affichage non reconnu.')
        return redirect(request.META.get('HTTP_REFERER', '/'))

    profile.theme_mode = mode
    profile.save(update_fields=['theme_mode'])

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({
            'ok': True,
            'theme': profile.theme,
            'mode': profile.theme_mode,
            'message': 'Mode d’affichage mis à jour.'
        })

    messages.success(request, 'Le mode d’affichage a été modifié.')
    return redirect(request.META.get('HTTP_REFERER', '/'))


# ==========================================================
# AFFICHER UN PROFIL PUBLIC
# ==========================================================

def public_profile(request, username):

    profile_user = get_object_or_404(
        User,
        username=username
    )

    profile, created = Profile.objects.get_or_create(
        user=profile_user
    )

    # Refuser l'accès aux profils privés pour les visiteurs étrangers.
    if not profile.is_public:
        if (
            not request.user.is_authenticated
            or request.user.pk != profile_user.pk
        ):
            return HttpResponseForbidden("Ce profil est privé.")

    # ======================================================
    # PUBLICATIONS DU MEMBRE
    # ======================================================

    articles = Article.objects.filter(
        author=profile_user,
        is_published=True,
        is_blocked=False
    )

    # Les visiteurs étrangers ne voient que les publications publiques.
    if (
        not request.user.is_authenticated
        or request.user.pk != profile_user.pk
    ):
        articles = articles.filter(
            visibility='public'
        )

    articles = articles.prefetch_related(
        'gallery_images'
    ).order_by(
        '-created_at'
    )

    # ======================================================
    # COMMENTAIRES DU MEMBRE
    # ======================================================

    comments = Comment.objects.filter(
        user=profile_user,
        article__is_published=True,
        article__is_blocked=False
    )

    if (
        request.user.is_authenticated
        and request.user.pk == profile_user.pk
    ):
        # Le propriétaire peut voir ses commentaires liés
        # à ses publications publiques et à ses publications privées.
        comments = comments.filter(
            Q(article__visibility='public')
            | Q(article__author=profile_user)
        )

    else:
        # Les visiteurs étrangers ne voient que les commentaires
        # liés aux publications publiques.
        comments = comments.filter(
            article__visibility='public'
        )

    comments = comments.select_related(
        'article'
    ).order_by(
        '-created_at'
    )[:20]

    # ======================================================
    # ÉTAT DE L'ABONNEMENT
    # ======================================================

    is_following = False

    if (
        request.user.is_authenticated
        and request.user.pk != profile_user.pk
    ):
        is_following = Follow.objects.filter(
            follower=request.user,
            followed=profile_user
        ).exists()

    # ======================================================
    # COMPTEURS D'ABONNEMENTS
    # ======================================================

    followers_count = Follow.objects.filter(
        followed=profile_user
    ).count()

    following_count = Follow.objects.filter(
        follower=profile_user
    ).count()

    # ======================================================
    # STORIES ACTIVES DU PROFIL
    # ======================================================

    profile_statuses = Status.objects.filter(
        user=profile_user,
        expires_at__gt=timezone.now()
    ).order_by('-created_at')


    # Identifier uniquement les images des stories.
    for status in profile_statuses:
        status.media_kind = ''

        if status.media:
            mime_type, _ = mimetypes.guess_type(status.media.name)

            if mime_type and mime_type.startswith('image/'):
                status.media_kind = 'image'

            elif mime_type and mime_type.startswith('video/'):
                status.media_kind = 'video'

            else:
                status.media_kind = 'file'

    # ======================================================
    # AFFICHAGE DU PROFIL
    # ======================================================

    return render(
        request,
        'accounts/public_profile.html',
        {
            'profile_user': profile_user,
            'profile': profile,
            'articles': articles,
            'comments': comments,
            'is_following': is_following,
            'followers_count': followers_count,
            'following_count': following_count,
            'profile_statuses': profile_statuses,
        }
    )

# ==========================================================
# AFFICHER LA LISTE DES ABONNÉS D'UN UTILISATEUR
# ==========================================================

@login_required
def profile_followers(request, username):

    profile_user = get_object_or_404(
        User,
        username=username
    )

    profile, _ = Profile.objects.get_or_create(
        user=profile_user
    )

    # Protéger les profils privés.
    if not profile.is_public and request.user.pk != profile_user.pk:
        return HttpResponseForbidden("Ce profil est privé.")

    # Récupérer les utilisateurs qui suivent ce membre.
    members = User.objects.filter(
        following_relations__followed=profile_user,
        is_active=True
    ).select_related(
        'profile'
    ).distinct().order_by(
        'username'
    )

    paginator = Paginator(members, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'accounts/profile_relationship_list.html',
        {
            'profile_user': profile_user,
            'members': page_obj.object_list,
            'page_obj': page_obj,
            'list_title': 'Abonnés',
            'list_description': (
                f"Les membres qui suivent {profile_user.username}."
            ),
        }
    )


# ==========================================================
# AFFICHER LA LISTE DES ABONNEMENTS D'UN UTILISATEUR
# ==========================================================

@login_required
def profile_following(request, username):

    profile_user = get_object_or_404(
        User,
        username=username
    )

    profile, _ = Profile.objects.get_or_create(
        user=profile_user
    )

    # Protéger les profils privés.
    if not profile.is_public and request.user.pk != profile_user.pk:
        return HttpResponseForbidden("Ce profil est privé.")

    # Récupérer les membres suivis par cet utilisateur.
    members = User.objects.filter(
        follower_relations__follower=profile_user,
        is_active=True
    ).select_related(
        'profile'
    ).distinct().order_by(
        'username'
    )

    paginator = Paginator(members, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'accounts/profile_relationship_list.html',
        {
            'profile_user': profile_user,
            'members': page_obj.object_list,
            'page_obj': page_obj,
            'list_title': 'Abonnements',
            'list_description': (
                f"Les membres suivis par {profile_user.username}."
            ),
        }
    )


# ==========================================================
# VALIDATION DU MÉDIA D'UN STATUT
# ==========================================================

def validate_status_media(media):
    """Valide une image de statut avant son enregistrement."""

    # Vérifie l'extension du fichier.
    extension = (
        '.' + media.name.rsplit('.', 1)[-1].lower()
        if '.' in media.name else ''
    )

    expected_format = ALLOWED_STATUS_IMAGE_FORMATS.get(extension)

    # Refuse tous les formats autres que JPG, JPEG et PNG.
    if not expected_format:
        return (
            "Format non autorisé. Utilise une image JPG, JPEG ou PNG."
        )

    # Vérifie la taille maximale de 2 Mo.
    if media.size > MAX_STATUS_IMAGE_SIZE:
        return "L'image du statut ne doit pas dépasser 2 Mo."

    try:
        media.seek(0)

        # Vérifie le véritable format de l'image.
        with PILImage.open(media) as opened_image:

            if opened_image.format != expected_format:
                return (
                    "Le contenu de l'image ne correspond pas "
                    "à son extension."
                )

            # Limite les dimensions à 40 millions de pixels.
            if opened_image.width * opened_image.height > 40_000_000:
                return "Les dimensions de cette image sont trop importantes."

            # Vérifie l'intégrité du fichier.
            opened_image.verify()

    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        SyntaxError,
        PILImage.DecompressionBombError
    ):
        return "L'image est invalide ou endommagée."

    finally:
        media.seek(0)

    return None




# ==========================================================
# CRÉER UN STATUT
# ==========================================================

@login_required
@active_account_required
def create_status(request):
    # Affichage du formulaire de création du statut.
    if request.method == 'GET':
        return render(request, 'accounts/create_status.html')

    # Seules les requêtes POST sont autorisées pour publier.
    if request.method != 'POST':
        return HttpResponseNotAllowed(['GET', 'POST'])

    text = request.POST.get('text', '').strip()
    media = request.FILES.get('media')

    # La légende est facultative, mais l'image est obligatoire.
    if not media:
        messages.error(
            request,
            "Ajoute une image JPG, JPEG ou PNG pour publier ton statut."
        )
        return redirect('create_status')

    # Vérifie la longueur de la légende.
    if len(text) > MAX_STATUS_TEXT_LENGTH:
        messages.error(
            request,
            "La légende ne peut pas dépasser 200 caractères."
        )
        return redirect('create_status')

    # Valide l'image du statut avant son enregistrement.
    media_error = validate_status_media(media)

    if media_error:
        messages.error(request, media_error)
        return redirect('create_status')

    # ======================================================
    # ENREGISTREMENT DU STATUT
    # ======================================================

    Status.objects.create(
        user=request.user,
        text=text,
        media=media
    )

    messages.success(
        request,
        "Ton statut a été publié avec succès."
    )

    return redirect('status_list')

# ==========================================================
# CONSULTER LES STATUTS DE SES CONTACTS
# ==========================================================

@login_required
@active_account_required
def status_list(request):

    track_activity(request.user)

    visible_user_ids = get_status_visible_user_ids(request.user)

    statuses_query = Status.objects.filter(
        user_id__in=visible_user_ids,
        expires_at__gt=timezone.now()
    ).select_related(
        'user',
        'user__profile'
    ).order_by('-created_at')

    # Permet d'afficher les statuts d'un contact précis.
    selected_username = request.GET.get('user', '').strip()

    selected_status_user = None

    if selected_username:

        selected_status_user = get_object_or_404(
            User,
            username=selected_username,
            pk__in=visible_user_ids
        )

        statuses_query = statuses_query.filter(
            user=selected_status_user
        )

    statuses = list(statuses_query)

    # Détermine le type de média pour le template.
    for status in statuses:

        status.media_kind = ''

        if status.media:

            mime_type, _ = mimetypes.guess_type(status.media.name)

            if mime_type and mime_type.startswith('image/'):
                status.media_kind = 'image'

            elif mime_type and mime_type.startswith('video/'):
                status.media_kind = 'video'

            else:
                status.media_kind = 'file'

    return render(request, 'accounts/statuses.html', {
        'statuses': statuses,
        'selected_status_user': selected_status_user,
    })

# ==========================================================
# ENREGISTRER LA CONSULTATION D'UNE STORY
# ==========================================================

@login_required
@active_account_required
@require_POST
def mark_status_viewed(request, status_id):

    status = get_object_or_404(
        Status.objects.select_related('user'),
        id=status_id,
        expires_at__gt=timezone.now()
    )

    # L'auteur ne compte pas comme spectateur de sa propre story.
    if status.user_id == request.user.pk:
        return JsonResponse({
            'ok': True,
            'already_viewed': True,
        })

    # Les stories privées ne peuvent pas être consultées par autrui.
    is_public_profile = Profile.objects.filter(
        user_id=status.user_id,
        is_public=True
    ).exists()

    if not is_public_profile:
        return JsonResponse({
            'ok': False,
            'error': "Cette story n'est pas accessible."
        }, status=403)

    # Une seule consultation par utilisateur et par story.
    _, created = StatusView.objects.get_or_create(
        status=status,
        user=request.user
    )

    return JsonResponse({
        'ok': True,
        'already_viewed': not created,
    })

# ==========================================================
# AFFICHER LE MÉDIA D'UN STATUT AUTORISÉ
# ==========================================================

def status_media(request, status_id):

    status = get_object_or_404(
        Status.objects.select_related('user'),
        id=status_id,
        expires_at__gt=timezone.now()
    )

    # Récupère les utilisateurs autorisés à consulter les stories.
    visible_user_ids = get_status_visible_user_ids(request.user)

    # Vérifie que le propriétaire de cette story
    # appartient bien à la liste des utilisateurs autorisés.
    if status.user_id not in visible_user_ids:
        raise Http404("Story introuvable.")

    if not status.media:
        raise Http404("Ce statut ne possède aucun média.")

    return serve_protected_file(
        status.media,
        as_attachment=False
    )

# ==========================================================
# STATUTS : SUPPRESSION PAR LE PROPRIÉTAIRE
# ==========================================================

@login_required
@active_account_required
@require_POST
def delete_status(request, status_id):

    status = get_object_or_404(
        Status,
        id=status_id,
        user=request.user
    )

    # Supprime le fichier du stockage avant l'enregistrement en base.
    # Si la suppression du média échoue, le statut reste en base.
    if status.media:
        status.media.delete(save=False)

    status.delete()

    messages.success(request, "Ton statut a été supprimé.")
    return redirect('status_list')


# ==========================================================
# ENVOYER UNE DEMANDE D'AMITIÉ
# ==========================================================

@login_required
@active_account_required
@require_POST
def send_friend_request(request, username):

    receiver = get_object_or_404(
        User,
        username=username
    )

    # Refuse les demandes envers soi-même.
    if receiver == request.user:
        return redirect('accueil')

    # Recherche d'une demande existante dans les deux sens.
    existing = Friendship.objects.filter(
        Q(requester=request.user, receiver=receiver) |
        Q(requester=receiver, receiver=request.user)
    ).first()

    if existing and existing.status == 'rejected':
        # Après un refus, l'une ou l'autre personne peut envoyer une nouvelle demande.
        existing.delete()
        existing = None

    if not existing:
        Friendship.objects.create(
            requester=request.user,
            receiver=receiver,
            status='pending'
        )

        notify(
            receiver,
            request.user,
            'friend_request',
            f"{request.user.username} vous a envoyé une demande d'amitié."
        )

    return redirect('public_profile', username=receiver.username)


# ==========================================================
# ACCEPTER OU REFUSER UNE DEMANDE D'AMITIÉ
# ==========================================================

@login_required
@active_account_required
@require_POST
def respond_friend_request(request, request_id):

    friendship = get_object_or_404(
        Friendship,
        id=request_id,
        receiver=request.user,
        status='pending'
    )

    action = request.POST.get('action')

    if action == 'accept':
        friendship.status = 'accepted'
        friendship.save(update_fields=['status'])

        notify(
            friendship.requester,
            request.user,
            'friend_accepted',
            f"{request.user.username} a accepté votre demande d'amitié."
        )

    elif action == 'reject':
        friendship.status = 'rejected'
        friendship.save(update_fields=['status'])

    return redirect('friends')


# ==========================================================
# LISTE DES AMIS ET DEMANDES REÇUES
# ==========================================================

@login_required
def friends_view(request):

    track_activity(request.user)

    friendships = Friendship.objects.filter(
        Q(requester=request.user, status='accepted') |
        Q(receiver=request.user, status='accepted')
    ).select_related('requester', 'receiver')

    requests_received = Friendship.objects.filter(
        receiver=request.user,
        status='pending'
    ).select_related('requester')

    # Recherche d'utilisateurs
    search_query = request.GET.get('q', '').strip()

    users_found = User.objects.none()

    if search_query:
        users_found = User.objects.filter(
            username__icontains=search_query
        ).exclude(
            id=request.user.id
        ).order_by('username')[:20]

    return render(request, 'accounts/friends.html', {
        'friendships': friendships,
        'requests_received': requests_received,
        'users_found': users_found,
        'search_query': search_query
    })



# ==========================================================
# CRÉER UN GROUPE
# ==========================================================

@login_required
@active_account_required
def create_group(request):

    if request.method == 'POST':

        # Récupère les informations envoyées par le formulaire.
        name = request.POST.get('name', '').strip()
        description = request.POST.get('description', '').strip()
        photo = request.FILES.get('photo')

        # Vérifie que le nom du groupe n'est pas vide.
        if not name:
            messages.error(
                request,
                "Le nom du groupe est obligatoire."
            )
            return redirect('create_group')

        # Vérifie la longueur du nom du groupe.
        if len(name) > 100:
            messages.error(
                request,
                "Le nom du groupe ne peut pas dépasser 100 caractères."
            )
            return redirect('create_group')

        # Vérifie la longueur de la description.
        if len(description) > 500:
            messages.error(
                request,
                "La description du groupe ne peut pas dépasser 500 caractères."
            )
            return redirect('create_group')

        # Valide la photo du groupe avant sa création.
        if photo:

            extension = (
                '.' + photo.name.rsplit('.', 1)[-1].lower()
                if '.' in photo.name else ''
            )

            expected_format = ALLOWED_IMAGE_FORMATS.get(extension)

            # Vérifie l'extension autorisée.
            if not expected_format:
                messages.error(
                    request,
                    "Format d'image non autorisé. Utilise JPG, JPEG, PNG ou WebP."
                )
                return redirect('create_group')

            # Vérifie la taille maximale.
            if photo.size > MAX_IMAGE_TOTAL_SIZE:
                messages.error(
                    request,
                    "La photo du groupe ne doit pas dépasser 8 Mo."
                )
                return redirect('create_group')

            try:
                photo.seek(0)

                # Vérifie le contenu réel de l'image.
                with PILImage.open(photo) as opened_image:

                    if opened_image.format != expected_format:
                        messages.error(
                            request,
                            "Le contenu du fichier ne correspond pas à son extension."
                        )
                        return redirect('create_group')

                    # Limite les dimensions à 40 millions de pixels.
                    if opened_image.width * opened_image.height > 40_000_000:
                        messages.error(
                            request,
                            "Les dimensions de la photo sont trop importantes."
                        )
                        return redirect('create_group')

                    # Vérifie l'intégrité de l'image.
                    opened_image.verify()

            except (
                UnidentifiedImageError,
                OSError,
                ValueError,
                SyntaxError,
                PILImage.DecompressionBombError
            ):
                messages.error(
                    request,
                    "La photo envoyée est invalide ou endommagée."
                )
                return redirect('create_group')

            finally:
                photo.seek(0)

        # Crée le groupe après validation des informations.
        group = ChatGroup.objects.create(
            name=name,
            description=description,
            photo=photo,
            creator=request.user
        )

        # Le créateur devient administrateur du groupe.
        GroupMembership.objects.create(
            group=group,
            user=request.user,
            role='admin'
        )

        return redirect('group_detail', group_id=group.id)

    return render(request, 'accounts/create_group.html')


# ==========================================================
# ENVOYER UNE INVITATION À UN GROUPE
# ==========================================================

@login_required
@active_account_required
@require_POST
def add_group_member(request, group_id):

    group = get_object_or_404(ChatGroup, id=group_id)

    # Seuls les administrateurs peuvent inviter.
    get_object_or_404(
        GroupMembership,
        group=group,
        user=request.user,
        role='admin'
    )

    username = request.POST.get('username', '').strip()

    if not username:
        messages.error(request, "Saisis un nom d'utilisateur.")
        return redirect('group_detail', group_id=group.id)

    # Récupération du destinataire.
    new_user = get_object_or_404(
        User,
        username=username,
        is_active=True
    )

    # Interdit de s'inviter soi-même.
    if new_user == request.user:
        messages.error(request, "Tu ne peux pas t'inviter toi-même.")
        return redirect('group_detail', group_id=group.id)

    # Vérifie que la personne n'est pas déjà membre.
    if GroupMembership.objects.filter(
        group=group,
        user=new_user
    ).exists():
        messages.info(
            request,
            f"{new_user.username} est déjà membre de ce groupe."
        )
        return redirect('group_detail', group_id=group.id)

    # Vérifie que les deux utilisateurs sont amis.
    is_friend = Friendship.objects.filter(
        (
            Q(requester=request.user, receiver=new_user) |
            Q(requester=new_user, receiver=request.user)
        ),
        status='accepted'
    ).exists()

    if not is_friend:
        messages.error(
            request,
            "Tu peux uniquement inviter une personne qui est ton amie."
        )
        return redirect('group_detail', group_id=group.id)

    # Crée une invitation en attente sans ajouter le membre.
    invitation, created = GroupInvitation.objects.get_or_create(
        group=group,
        invitee=new_user,
        status='pending',
        defaults={
            'invited_by': request.user
        }
    )

    # Crée la notification si l'invitation est nouvelle
    # ou si une ancienne invitation n'a pas encore de notification.
    notification_exists = Notification.objects.filter(
        recipient=new_user,
        group_invitation=invitation
    ).exists()

    if created or not notification_exists:
        notify(
            new_user,
            request.user,
            'group_invite',
            f"{request.user.username} t'invite à rejoindre le groupe {group.name}.",
            group_invitation=invitation
        )

    if created:
        messages.success(
            request,
            f"Invitation envoyée à {new_user.username}."
        )
    else:
        messages.info(
            request,
            f"Une invitation est déjà en attente pour {new_user.username}."
        )

    return redirect('group_detail', group_id=group.id)

# ==========================================================
# ACCEPTER OU REFUSER UNE INVITATION À UN GROUPE
# ==========================================================

@login_required
@active_account_required
@require_POST
def respond_group_invitation(request, invitation_id):

    # Seul le destinataire peut répondre à son invitation.
    invitation = get_object_or_404(
        GroupInvitation.objects.select_related(
            'group',
            'invited_by'
        ),
        id=invitation_id,
        invitee=request.user,
        status='pending'
    )

    action = request.POST.get('action')

    if action == 'accept':

        # Ajoute le membre uniquement après son acceptation.
        GroupMembership.objects.get_or_create(
            group=invitation.group,
            user=request.user,
            defaults={
                'role': 'member'
            }
        )

        invitation.status = 'accepted'

        messages.success(
            request,
            f"Tu as rejoint le groupe {invitation.group.name}."
        )

    elif action == 'reject':

        invitation.status = 'rejected'

        messages.info(
            request,
            f"Tu as refusé l'invitation au groupe {invitation.group.name}."
        )

    else:
        messages.error(request, "Action invalide.")
        return redirect('notifications')

    invitation.responded_at = timezone.now()

    invitation.save(update_fields=[
        'status',
        'responded_at'
    ])

    # Marque la notification associée comme lue.
    Notification.objects.filter(
        recipient=request.user,
        group_invitation=invitation
    ).update(is_read=True)

    return redirect('notifications')

def _message_action_response(request, *, success, message, redirect_url=None, extra=None, status=200):
    """Répond en JSON pour les actions AJAX, sinon redirige vers la conversation."""
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        payload = {'ok': success, 'message': message}
        if extra:
            payload.update(extra)
        return JsonResponse(payload, status=status)
    return redirect(redirect_url or request.META.get('HTTP_REFERER', '/accounts/messages/'))


def _user_can_access_message(message, user):
    """
    Vérifie les droits d'accès à un message.

    Groupe : appartenance active obligatoire.
    Privé : participation à la conversation ET amitié acceptée.
    """

    if message.group_id:
        return active_group_membership(message.group, user)

    # Vérification des participants à une conversation privée.
    if message.recipient_id is not None:
        is_participant = user.pk in {
            message.sender_id,
            message.recipient_id
        }

        if not is_participant:
            return False

        other_user = (
            message.recipient
            if message.sender_id == user.pk
            else message.sender
        )

        return users_are_accepted_friends(user, other_user)

    return False

# ==========================================================
# OUTILS DES MESSAGES ÉPHÉMÈRES
# ==========================================================

EPHEMERAL_DURATIONS = {30, 60, 300, 3600, 86400, 604800}


def private_chat_settings(user_one, user_two):
    """Retourne les réglages uniques d'une conversation privée."""
    first, second = sorted([user_one, user_two], key=lambda item: item.pk)
    setting, _ = ConversationSetting.objects.get_or_create(
        user_a=first,
        user_b=second,
        group=None
    )
    return setting


def activate_message_expiration(message, start_at=None):
    """Démarre le compte à rebours une seule fois."""
    if not message.ephemeral_duration_seconds or message.expires_at:
        return
    started_at = start_at or timezone.now()
    message.ephemeral_started_at = started_at
    message.expires_at = started_at + timedelta(
        seconds=message.ephemeral_duration_seconds
    )
    message.save(update_fields=['ephemeral_started_at', 'expires_at'])


def mark_messages_delivered(queryset):
    """Enregistre la réception et démarre les messages configurés sur réception."""
    now = timezone.now()
    pending = list(queryset.filter(delivered_at__isnull=True))
    for message in pending:
        message.delivered_at = now
        message.save(update_fields=['delivered_at'])
        if message.ephemeral_start_mode == 'received':
            activate_message_expiration(message, now)


def mark_messages_read_for_user(queryset, user):
    """Crée les accusés de lecture et lance les comptes à rebours concernés."""
    pending = list(
        queryset.exclude(sender=user)
        .exclude(read_receipts__user=user)
    )
    if not pending:
        return
    MessageRead.objects.bulk_create(
        [MessageRead(message=message, user=user) for message in pending],
        ignore_conflicts=True
    )
    now = timezone.now()
    for message in pending:
        if message.ephemeral_start_mode == 'read':
            activate_message_expiration(message, now)


def purge_expired_messages(queryset):
    """Supprime les messages arrivés à expiration et leurs pièces jointes."""
    expired = list(queryset.filter(expires_at__lte=timezone.now()).only('id', 'attachment'))
    for message in expired:
        if message.attachment:
            message.attachment.delete(save=False)
        message.delete()


# ==========================================================
# VALIDATION DES PIÈCES JOINTES DE LA MESSAGERIE
# ==========================================================

def validate_message_attachment(attachment):
    """Vérifie la taille, le format et le contenu d'une pièce jointe."""

    if not attachment:
        return None

    # Vérifie la taille maximale.
    if attachment.size > MAX_MESSAGE_ATTACHMENT_SIZE:
        return "La pièce jointe ne doit pas dépasser 50 Mo."

    extension = (
        '.' + attachment.name.rsplit('.', 1)[-1].lower()
        if '.' in attachment.name else ''
    )

    try:
        attachment.seek(0)

        # Vérifie les images avec Pillow.
        if extension in ALLOWED_IMAGE_FORMATS:
            expected_format = ALLOWED_IMAGE_FORMATS[extension]

            with PILImage.open(attachment) as opened_image:
                if opened_image.format != expected_format:
                    return "Le contenu de l'image ne correspond pas à son extension."

                if opened_image.width * opened_image.height > 40_000_000:
                    return "Les dimensions de l'image sont trop importantes."

                opened_image.verify()

        # Vérifie les vidéos avec leur signature.
        elif extension in ALLOWED_VIDEO_EXTENSIONS:
            header = attachment.read(12)

            if extension == '.webm':
                valid_signature = header.startswith(b'\x1A\x45\xDF\xA3')
            else:
                valid_signature = (
                    len(header) >= 12 and header[4:8] == b'ftyp'
                )

            if not valid_signature:
                return "Le fichier vidéo est invalide."

        # Vérifie les documents autorisés.
        elif extension in ALLOWED_MESSAGE_DOCUMENTS:
            header = attachment.read(8)

            if extension == '.pdf' and not header.startswith(b'%PDF-'):
                return "Le fichier PDF est invalide."

            if extension == '.zip' and not header.startswith(b'PK'):
                return "Le fichier ZIP est invalide."

            if extension in {'.doc', '.xls', '.ppt'}:
                if not header.startswith(b'\xD0\xCF\x11\xE0'):
                    return "Le document Office est invalide."

            if extension in {'.docx', '.xlsx', '.pptx'}:
                if not header.startswith(b'PK'):
                    return "Le document Office est invalide."

            if extension in {'.txt', '.csv'}:
                attachment.seek(0)
                sample = attachment.read(8192)

                if b'\x00' in sample:
                    return "Le fichier texte ou CSV est invalide."

        else:
            return "Ce type de pièce jointe n'est pas autorisé."

    except (
        UnidentifiedImageError,
        OSError,
        ValueError,
        SyntaxError,
        PILImage.DecompressionBombError
    ):
        return "Le fichier envoyé est invalide ou endommagé."

    finally:
        attachment.seek(0)

    return None

def create_conversation_message(request, *, sender, recipient=None, group=None, setting):
    """Crée un message permanent ou éphémère selon les réglages du chat."""

    content = request.POST.get('content', '').strip()
    attachment = request.FILES.get('attachment')

    # Refuse les messages totalement vides.
    if not content and not attachment:
        return None

    # Vérifie la pièce jointe avant de créer le message.
    if attachment:
        attachment_error = validate_message_attachment(attachment)

        if attachment_error:
            messages.error(request, attachment_error)
            return None

    duration = None
    start_mode = ''
    if setting.enabled:
        duration = setting.duration_seconds
        override = request.POST.get('ephemeral_duration_override', '').strip()
        if override:
            try:
                override_seconds = int(override)
            except ValueError:
                override_seconds = 0
            if override_seconds in EPHEMERAL_DURATIONS:
                duration = override_seconds
        start_mode = setting.start_mode

    message = Message.objects.create(
        sender=sender,
        recipient=recipient,
        group=group,
        content=content,
        attachment=attachment,
        ephemeral_duration_seconds=duration,
        ephemeral_start_mode=start_mode
    )

    # L'envoi démarre immédiatement le compte à rebours.
    if duration and start_mode == 'sent':
        activate_message_expiration(message, message.created_at)
    return message


def update_ephemeral_setting(request, setting, return_url):
    enabled = request.POST.get('enabled') == 'on'
    start_mode = request.POST.get('start_mode', 'read')
    try:
        duration = int(request.POST.get('duration_seconds', '86400'))
    except ValueError:
        duration = 0

    if start_mode not in {'sent', 'received', 'read'} or duration not in EPHEMERAL_DURATIONS:
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'ok': False, 'error': 'Paramètres éphémères invalides.'}, status=400)
        messages.error(request, 'Paramètres éphémères invalides.')
        return redirect(return_url)

    setting.enabled = enabled
    setting.start_mode = start_mode
    setting.duration_seconds = duration
    setting.save(update_fields=['enabled', 'start_mode', 'duration_seconds', 'updated_at'])

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({
            'ok': True,
            'enabled': setting.enabled,
            'start_mode': setting.start_mode,
            'duration_seconds': setting.duration_seconds,
            'message': 'Réglages de la conversation enregistrés.'
        })
    messages.success(request, 'Réglages de la conversation enregistrés.')
    return redirect(return_url)


@login_required
@active_account_required
@require_POST
def update_private_ephemeral_settings(request, username):
    other_user = get_object_or_404(User, username=username)
    if other_user == request.user:
        return HttpResponseForbidden('Conversation invalide.')
    
    if not users_are_accepted_friends(request.user, other_user):
        return HttpResponseForbidden(
            "Tu dois être ami avec cet utilisateur pour modifier les paramètres de messagerie."
        )
    setting = private_chat_settings(request.user, other_user)
    return update_ephemeral_setting(
        request, setting,
        reverse('private_conversation', args=[other_user.username])
    )


@login_required
@active_account_required
@require_POST
def update_group_ephemeral_settings(request, group_id):
    group = get_object_or_404(ChatGroup, id=group_id)
    if not active_group_membership(group, request.user):
        return HttpResponseForbidden('Vous ne faites pas partie de ce groupe.')
    setting, _ = ConversationSetting.objects.get_or_create(group=group)
    return update_ephemeral_setting(
        request, setting,
        reverse('group_detail', args=[group.id])
    )



# ==========================================================
# CONSULTER UN GROUPE
# ==========================================================

@login_required
@active_account_required
def group_detail(request, group_id):

    track_activity(request.user)

    group = get_object_or_404(ChatGroup, id=group_id)

    # Vérifie que l'utilisateur appartient au groupe.
    if not active_group_membership(group, request.user):
        return HttpResponseForbidden(
            "Vous ne faites pas partie de ce groupe."
        )

    # Récupère l'état personnel de la conversation.
    conversation_state = ConversationState.objects.filter(
        user=request.user,
        group=group,
        peer__isnull=True
    ).first()

    # Exclut les messages masqués par l'utilisateur.
    conversation_query = group.messages.exclude(
        hidden_for_users__user=request.user
    )

    # Respecte la date à partir de laquelle l'utilisateur a vidé son historique.
    if conversation_state and conversation_state.cleared_at:
        conversation_query = conversation_query.filter(
            created_at__gt=conversation_state.cleared_at
        )

    # Supprime les messages expirés.
    purge_expired_messages(conversation_query)

    # Marque les messages reçus comme distribués.
    incoming_messages = conversation_query.exclude(
        sender=request.user
    )
    mark_messages_delivered(incoming_messages)

    # Enregistre les lectures.
    mark_messages_read_for_user(
        conversation_query,
        request.user
    )

    # Récupère les messages du groupe.
    messages_list = list(
        conversation_query
        .select_related('sender')
        .prefetch_related('read_receipts')
        .order_by('created_at')
    )

    # Sépare les médias et les documents.
    media_messages = []
    document_messages = []

    for item in messages_list:

        if not item.attachment:
            continue

        # Le modèle Message calcule automatiquement le type MIME.
        if item.attachment_mime.startswith(('image/', 'video/')):
            media_messages.append(item)
        else:
            document_messages.append(item)

    # Récupère les paramètres des messages éphémères.
    ephemeral_settings, _ = ConversationSetting.objects.get_or_create(
        group=group
    )

    # Récupère les membres du groupe.
    members = GroupMembership.objects.filter(
        group=group
    ).select_related('user')

    # Vérifie si l'utilisateur est administrateur.
    is_group_admin = GroupMembership.objects.filter(
        group=group,
        user=request.user,
        role='admin'
    ).exists()

    return render(
        request,
        'accounts/group_detail.html',
        {
            'group': group,
            'messages_list': messages_list,
            'media_messages': media_messages,
            'document_messages': document_messages,
            'members': members,
            'current_user': request.user,
            'is_group_admin': is_group_admin,
            'ephemeral_settings': ephemeral_settings,
            'conversation_state': conversation_state,
        }
    )



# ==========================================================
# ENVOYER UN MESSAGE PRIVÉ
# ==========================================================

@login_required
@active_account_required
@require_POST
def send_private_message(request, username):
    recipient = get_object_or_404(User, username=username)
    if recipient == request.user:
        return HttpResponseForbidden('Tu ne peux pas t’envoyer un message à toi-même.')

    # Seuls les amis ayant accepté la demande peuvent échanger des messages.
    if not users_are_accepted_friends(request.user, recipient):
        return HttpResponseForbidden(
            "Tu dois attendre l'acceptation de la demande d'amitié avant d'envoyer un message."
        )

    setting = private_chat_settings(request.user, recipient)
    message = create_conversation_message(
        request,
        sender=request.user,
        recipient=recipient,
        setting=setting
    )
    if message:
        notify(
            recipient,
            request.user,
            'message',
            f"Nouveau message de {request.user.username}."
        )
    return redirect('private_conversation', username=recipient.username)


# ==========================================================
# ENVOYER UN MESSAGE DANS UN GROUPE
# ==========================================================

@login_required
@active_account_required
@require_POST
def send_group_message(request, group_id):
    group = get_object_or_404(ChatGroup, id=group_id)
    if not active_group_membership(group, request.user):
        return HttpResponseForbidden('Accès refusé.')
    setting, _ = ConversationSetting.objects.get_or_create(group=group)
    create_conversation_message(
        request,
        sender=request.user,
        group=group,
        setting=setting
    )
    return redirect('group_detail', group_id=group.id)


# ==========================================================
# MARQUER UN MESSAGE COMME LU
# ==========================================================

@login_required
@active_account_required
@require_POST
def mark_message_read(request, message_id):

    message = get_object_or_404(Message, id=message_id)

    # Vérifie que l'utilisateur est bien destinataire.
    is_private_recipient = message.recipient == request.user

    is_group_member = (
        message.group is not None
        and active_group_membership(message.group, request.user)
    )

    if not (is_private_recipient or is_group_member):
        return HttpResponseForbidden("Accès refusé.")
    
    # Une lecture privée nécessite une amitié acceptée.
    if is_private_recipient and not users_are_accepted_friends(
        request.user,
        message.sender
    ):
        return HttpResponseForbidden(
            "L'amitié doit être acceptée pour consulter ce message."
        )

    # Un message déjà expiré ne peut plus être consulté.
    if message.expires_at and message.expires_at <= timezone.now():
        purge_expired_messages(Message.objects.filter(pk=message.pk))
        raise Http404('Ce message éphémère a expiré.')

    # L'expéditeur ne se marque pas lui-même comme lecteur.
    if message.sender != request.user:
        if message.delivered_at is None:
            message.delivered_at = timezone.now()
            message.save(update_fields=['delivered_at'])
            if message.ephemeral_start_mode == 'received':
                activate_message_expiration(message, message.delivered_at)
        MessageRead.objects.get_or_create(message=message, user=request.user)
        if message.ephemeral_start_mode == 'read':
            activate_message_expiration(message)

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({'ok': True})
    return redirect(request.META.get('HTTP_REFERER', '/'))


# ==========================================================
# BOÎTE DE RÉCEPTION
# ==========================================================

@login_required
@active_account_required
def inbox_view(request):
    track_activity(request.user)
    search_query = request.GET.get('q', '').strip()
    active_filter = request.GET.get('filter', 'all')
    if active_filter not in {'all', 'unread', 'groups', 'contacts'}:
        active_filter = 'all'

    # Supprime les messages privés et collectifs expirés.
    purge_expired_messages(
        Message.objects.filter(expires_at__lte=timezone.now())
    )

    # Récupère uniquement les amitiés acceptées.
    friendships = Friendship.objects.filter(
        Q(requester=request.user) | Q(receiver=request.user),
        status='accepted'
    ).select_related('requester__profile', 'receiver__profile')

    # Identifiants des utilisateurs dont l'amitié est acceptée.
    accepted_friend_ids = set()

    for friendship in friendships:
        contact_id = (
            friendship.receiver_id
            if friendship.requester_id == request.user.id
            else friendship.requester_id
        )
        accepted_friend_ids.add(contact_id)

    # Marque comme distribués uniquement les messages
    # provenant d'amis dont la demande est acceptée.
    mark_messages_delivered(
        Message.objects.filter(
            recipient=request.user,
            sender_id__in=accepted_friend_ids,
            delivered_at__isnull=True,
            group__isnull=True
        )
    )

    contacts = []
    for friendship in friendships:
        contact = friendship.receiver if friendship.requester_id == request.user.id else friendship.requester
        if contact.is_active and (not search_query or search_query.casefold() in contact.username.casefold()):
            contacts.append(contact)
    contacts.sort(key=lambda contact: contact.username.casefold())

    # Dernier message privé visible après effacement personnel et masquages individuels.
    private_messages = Message.objects.filter(group__isnull=True).filter(
        Q(sender=request.user) | Q(recipient=request.user)
    ).exclude(hidden_for_users__user=request.user).select_related(
        'sender', 'recipient'
    ).order_by('-created_at')
    state_by_peer = {
        state.peer_id: state.cleared_at
        for state in ConversationState.objects.filter(user=request.user, group__isnull=True)
    }
    
    conversations_by_peer = {}

    for message in private_messages:

        other_user = (
            message.recipient
            if message.sender_id == request.user.id
            else message.sender
        )

        # Refuse toute conversation sans amitié acceptée.
        if not other_user or other_user.id not in accepted_friend_ids:
            continue

        # Une seule entrée par interlocuteur.
        if other_user.id in conversations_by_peer:
            continue

        cleared_at = state_by_peer.get(other_user.id)

        if cleared_at and message.created_at <= cleared_at:
            continue

        unread_count = Message.objects.filter(
            sender=other_user,
            recipient=request.user,
            group__isnull=True
        ).exclude(
            hidden_for_users__user=request.user
        ).exclude(
            read_receipts__user=request.user
        ).count()

        conversations_by_peer[other_user.id] = {
            'other_user': other_user,
            'last_message': message,
            'unread_count': unread_count,
        }

    conversations = list(conversations_by_peer.values())

    groups_queryset = ChatGroup.objects.filter(memberships__user=request.user).distinct().order_by('-created_at')
    group_conversations = []
    group_states = {
        state.group_id: state.cleared_at
        for state in ConversationState.objects.filter(user=request.user, group__isnull=False)
    }
    for group in groups_queryset:
        group_messages = group.messages.exclude(hidden_for_users__user=request.user)
        cleared_at = group_states.get(group.id)
        if cleared_at:
            group_messages = group_messages.filter(created_at__gt=cleared_at)
        last_message = group_messages.order_by('-created_at').first()
        # Après « Effacer la discussion », le groupe réapparaît au prochain message.
        if cleared_at and last_message is None:
            continue
        unread_count = group_messages.exclude(sender=request.user).exclude(
            read_receipts__user=request.user
        ).count()
        group_conversations.append({
            'group': group,
            'last_message': last_message,
            'unread_count': unread_count,
        })

    if active_filter == 'unread':
        conversations = [item for item in conversations if item['unread_count'] > 0]
        group_conversations = [item for item in group_conversations if item['unread_count'] > 0]
    elif active_filter == 'groups':
        conversations = []
    elif active_filter == 'contacts':
        conversations = []
        group_conversations = []

    return render(request, 'accounts/inbox.html', {
        'conversations': conversations,
        'groups': group_conversations,
        'contacts': contacts,
        'search_query': search_query,
        'active_filter': active_filter,
    })

# ==========================================================
# COMPTEUR DES MESSAGES NON LUS — PRIVÉS ET GROUPES
# ==========================================================

@login_required
@active_account_required
@require_GET
def unread_messages_count(request):
    """Retourne le nombre de messages non lus pour l'utilisateur connecté."""

    now = timezone.now()
    user = request.user
    total_unread = 0

    # Récupère les utilisateurs avec lesquels l'amitié est acceptée.
    accepted_friendships = Friendship.objects.filter(
        Q(requester=user) | Q(receiver=user),
        status='accepted'
    ).values_list('requester_id', 'receiver_id')

    accepted_friend_ids = set()

    for requester_id, receiver_id in accepted_friendships:
        accepted_friend_ids.add(
            receiver_id if requester_id == user.pk else requester_id
        )

    # Exclure les messages expirés.
    active_messages = Message.objects.filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=now)
    )

    # Récupérer les dates d'effacement des conversations privées.
    private_states = {
        state.peer_id: state.cleared_at
        for state in ConversationState.objects.filter(
            user=user,
            group__isnull=True
        )
    }

    # Compter les messages privés reçus et non lus.
    private_senders = active_messages.filter(
        recipient=user,
        group__isnull=True,
        sender_id__in=accepted_friend_ids
    ).exclude(
        hidden_for_users__user=user
    ).exclude(
        read_receipts__user=user
    ).values_list('sender_id', flat=True).distinct()

    for sender_id in private_senders:
        messages_query = active_messages.filter(
            sender_id=sender_id,
            recipient=user,
            group__isnull=True
        ).exclude(
            hidden_for_users__user=user
        ).exclude(
            read_receipts__user=user
        )

        cleared_at = private_states.get(sender_id)

        if cleared_at:
            messages_query = messages_query.filter(
                created_at__gt=cleared_at
            )

        total_unread += messages_query.count()

    # Récupérer les dates d'effacement des conversations de groupe.
    group_states = {
        state.group_id: state.cleared_at
        for state in ConversationState.objects.filter(
            user=user,
            group__isnull=False
        )
    }

    # Compter les messages non lus dans chaque groupe.
    groups = ChatGroup.objects.filter(
        memberships__user=user
    ).distinct()

    for group in groups:
        group_messages = active_messages.filter(
            group=group
        ).exclude(
            hidden_for_users__user=user
        ).exclude(
            sender=user
        ).exclude(
            read_receipts__user=user
        )

        cleared_at = group_states.get(group.id)

        if cleared_at:
            group_messages = group_messages.filter(
                created_at__gt=cleared_at
            )

        total_unread += group_messages.count()

    return JsonResponse({
        'unread_count': total_unread
    })


# ==========================================================
# CONVERSATION PRIVÉE
# ==========================================================

@login_required
@active_account_required
def private_conversation(request, username):
    track_activity(request.user)
    other_user = get_object_or_404(User, username=username)
    if other_user == request.user:
        return redirect('accueil')
    
    # Interdit l'ouverture d'une conversation sans amitié acceptée.
    if not users_are_accepted_friends(request.user, other_user):
        messages.warning(
            request,
            "Cette conversation est accessible uniquement entre amis acceptés."
        )
        return redirect('inbox')

    conversation_state = ConversationState.objects.filter(
        user=request.user, peer=other_user, group__isnull=True
    ).first()
    conversation_query = Message.objects.filter(group__isnull=True).filter(
        Q(sender=request.user, recipient=other_user)
        | Q(sender=other_user, recipient=request.user)
    ).exclude(hidden_for_users__user=request.user)
    if conversation_state and conversation_state.cleared_at:
        conversation_query = conversation_query.filter(created_at__gt=conversation_state.cleared_at)

    purge_expired_messages(conversation_query)
    mark_messages_delivered(
        conversation_query.filter(sender=other_user, recipient=request.user)
    )
    mark_messages_read_for_user(conversation_query, request.user)
    messages_list = conversation_query.select_related('sender').prefetch_related(
        'read_receipts'
    ).order_by('created_at')
    ephemeral_settings = private_chat_settings(request.user, other_user)

    return render(request, 'accounts/private_conversation.html', {
        'other_user': other_user,
        'messages_list': messages_list,
        'current_user': request.user,
        'ephemeral_settings': ephemeral_settings,
        'conversation_state': conversation_state,
    })




# ==========================================================
# MODIFIER / MASQUER UN MESSAGE POUR SOI
# ==========================================================

@login_required
@active_account_required
@require_POST
def edit_message(request, message_id):
    message = get_object_or_404(Message.objects.select_related('group'), pk=message_id)
    if message.sender_id != request.user.pk:
        return HttpResponseForbidden("Tu peux uniquement modifier tes propres messages.")
    if not _user_can_access_message(message, request.user):
        return HttpResponseForbidden("Accès refusé.")
    if message.expires_at and message.expires_at <= timezone.now():
        return JsonResponse({'ok': False, 'error': 'Ce message a expiré.'}, status=410)
    content = request.POST.get('content', '').strip()
    if not content:
        return JsonResponse({'ok': False, 'error': 'Le texte du message ne peut pas être vide.'}, status=400)
    message.content = content
    message.edited_at = timezone.now()
    message.save(update_fields=['content', 'edited_at'])
    return _message_action_response(
        request, success=True, message='Message modifié.',
        extra={'message_id': message.pk, 'content': message.content,
               'edited_label': 'Modifié'},
        redirect_url=request.META.get('HTTP_REFERER', '/')
    )


# ==========================================================
# RÉCEPTION AUTOMATIQUE DES MESSAGES PRIVÉS — AJAX
# ==========================================================

@login_required
@active_account_required
@require_GET
def poll_private_messages(request, username):
    """Récupère les nouveaux messages d'une conversation privée."""

    other_user = get_object_or_404(User, username=username)

    if other_user == request.user:
        return JsonResponse(
            {'ok': False, 'error': 'Conversation invalide.'},
            status=400
        )
    
    # Bloque également la récupération AJAX des messages privés.
    if not users_are_accepted_friends(request.user, other_user):
        return JsonResponse(
            {
                'ok': False,
                'error': "L'amitié doit être acceptée pour accéder aux messages."
            },
            status=403
        )

    # Reconstruit la conversation en respectant les messages masqués.
    conversation_state = ConversationState.objects.filter(
        user=request.user,
        peer=other_user,
        group__isnull=True
    ).first()

    conversation_query = Message.objects.filter(
        group__isnull=True
    ).filter(
        Q(sender=request.user, recipient=other_user)
        | Q(sender=other_user, recipient=request.user)
    ).exclude(
        hidden_for_users__user=request.user
    )

    # Respecte l'effacement de conversation propre à cet utilisateur.
    if conversation_state and conversation_state.cleared_at:
        conversation_query = conversation_query.filter(
            created_at__gt=conversation_state.cleared_at
        )

    # Supprime les messages expirés avant de les transmettre.
    purge_expired_messages(conversation_query)

    # Met à jour la livraison et la lecture à chaque interrogation.
    mark_messages_delivered(
        conversation_query.filter(
            sender=other_user,
            recipient=request.user
        )
    )
    mark_messages_read_for_user(conversation_query, request.user)

    # Récupère les nouveaux messages avec un curseur précis.
    # La date et l'UUID permettent de départager les messages
    # créés au même instant, sans en perdre.

    after_value = request.GET.get('after', '').strip()
    after_id = request.GET.get('after_id', '').strip()

    after_datetime = None
    after_uuid = None

    if after_value:
        from django.utils.dateparse import parse_datetime

        after_datetime = parse_datetime(after_value)

        if after_datetime and timezone.is_naive(after_datetime):
            after_datetime = timezone.make_aware(after_datetime)

    if after_datetime and after_id:
        from uuid import UUID

        try:
            after_uuid = UUID(after_id)
        except (ValueError, TypeError):
            after_uuid = None

    new_messages_query = conversation_query

    if after_datetime and after_uuid:
        new_messages_query = new_messages_query.filter(
            Q(created_at__gt=after_datetime)
            | Q(
                created_at=after_datetime,
                id__gt=after_uuid
            )
        )

    elif after_datetime:
        # Compatibilité avec les anciens curseurs incomplets.
        new_messages_query = new_messages_query.filter(
            created_at__gte=after_datetime
        )

    # Récupère les 50 premiers messages en attente,
    # dans l'ordre chronologique.
    new_messages = list(
        new_messages_query
        .select_related('sender', 'sender__profile')
        .prefetch_related('read_receipts__user')
        .order_by('created_at', 'id')[:50]
    )

    # Réutilise exactement le même rendu que l'historique initial.
    messages_html = ''.join(
        render_to_string(
            'accounts/partials/private_message_item.html',
            {
                'message': message,
                'current_user': request.user,
            },
            request=request
        )
        for message in new_messages
    )

    # Actualise les accusés de lecture des messages envoyés.
    own_messages = (
        conversation_query
        .filter(sender=request.user, recipient=other_user)
        .prefetch_related('read_receipts__user')
        .order_by('-created_at')[:50]
    )

    receipts = []

    for message in own_messages:
        readers = [
            {
                'username': receipt.user.username,
                'read_at': timezone.localtime(
                    receipt.read_at
                ).strftime('%d/%m %H:%M')
            }
            for receipt in message.read_receipts.all()
        ]

        receipts.append({
            'message_id': str(message.id),
            'readers': readers,
        })

    return JsonResponse({
        'ok': True,
        'messages_html': messages_html,
        'receipts': receipts,
    })


# ==========================================================
# RÉCEPTION AUTOMATIQUE DES MESSAGES DE GROUPE — AJAX
# ==========================================================

@login_required
@active_account_required
@require_GET
def poll_group_messages(request, group_id):
    """Récupère les nouveaux messages d'un groupe."""

    group = get_object_or_404(ChatGroup, id=group_id)

    # Vérifie que l'utilisateur appartient toujours au groupe.
    if not active_group_membership(group, request.user):
        return JsonResponse(
            {
                'ok': False,
                'error': 'Tu ne fais pas partie de ce groupe.'
            },
            status=403
        )

    # Récupère l'état personnel de la conversation.
    conversation_state = ConversationState.objects.filter(
        user=request.user,
        group=group,
        peer__isnull=True
    ).first()

    # Reconstruit la conversation en respectant les messages masqués.
    conversation_query = Message.objects.filter(
        group=group
    ).exclude(
        hidden_for_users__user=request.user
    )

    # Respecte l'effacement individuel de la conversation.
    if conversation_state and conversation_state.cleared_at:
        conversation_query = conversation_query.filter(
            created_at__gt=conversation_state.cleared_at
        )

    # Supprime les messages expirés.
    purge_expired_messages(conversation_query)

    # Met à jour les informations de distribution et de lecture.
    mark_messages_delivered(
        conversation_query.exclude(sender=request.user)
    )
    mark_messages_read_for_user(
        conversation_query,
        request.user
    )

    # Récupère le curseur date + UUID transmis par le navigateur.
    after_value = request.GET.get('after', '').strip()
    after_id = request.GET.get('after_id', '').strip()

    after_datetime = None
    after_uuid = None

    if after_value:
        from django.utils.dateparse import parse_datetime

        after_datetime = parse_datetime(after_value)

        if after_datetime and timezone.is_naive(after_datetime):
            after_datetime = timezone.make_aware(after_datetime)

    if after_datetime and after_id:
        from uuid import UUID

        try:
            after_uuid = UUID(after_id)
        except (ValueError, TypeError):
            after_uuid = None

    new_messages_query = conversation_query

    # Départage les messages ayant exactement la même date.
    if after_datetime and after_uuid:
        new_messages_query = new_messages_query.filter(
            Q(created_at__gt=after_datetime)
            | Q(
                created_at=after_datetime,
                id__gt=after_uuid
            )
        )

    elif after_datetime:
        # Compatibilité avec les curseurs incomplets.
        new_messages_query = new_messages_query.filter(
            created_at__gte=after_datetime
        )

    # Récupère les 50 premiers messages dans l'ordre chronologique.
    new_messages = list(
        new_messages_query
        .select_related('sender', 'sender__profile')
        .prefetch_related('read_receipts__user')
        .order_by('created_at', 'id')[:50]
    )

    # Génère le HTML des nouveaux messages.
    messages_html = ''.join(
        render_to_string(
            'accounts/partials/group_message_item.html',
            {
                'message': message,
                'current_user': request.user,
            },
            request=request
        )
        for message in new_messages
    )

    # Actualise les accusés de lecture des messages envoyés
    # par l'utilisateur connecté dans ce groupe.
    own_messages = (
        conversation_query
        .filter(sender=request.user)
        .prefetch_related('read_receipts__user')
        .order_by('-created_at', '-id')[:50]
    )

    receipts = []

    for message in own_messages:
        readers = [
            {
                'username': receipt.user.username,
                'read_at': timezone.localtime(
                    receipt.read_at
                ).strftime('%d/%m %H:%M')
            }
            for receipt in message.read_receipts.all()
        ]

        receipts.append({
            'message_id': str(message.id),
            'readers': readers,
        })

    return JsonResponse({
        'ok': True,
        'messages_html': messages_html,
        'receipts': receipts,
    })


@login_required
@active_account_required
@require_POST
def hide_message_for_me(request, message_id):
    message = get_object_or_404(Message.objects.select_related('group'), pk=message_id)
    if not _user_can_access_message(message, request.user):
        return HttpResponseForbidden("Tu ne participes pas à cette conversation.")
    MessageHiddenForUser.objects.get_or_create(message=message, user=request.user)
    return _message_action_response(
        request, success=True, message='Message masqué dans ton historique.',
        extra={'message_id': message.pk, 'hidden': True}
    )


@login_required
@active_account_required
@require_POST
def clear_private_conversation(request, username):
    other_user = get_object_or_404(User, username=username)
    if other_user == request.user:
        return HttpResponseForbidden('Conversation invalide.')
    
    if not users_are_accepted_friends(request.user, other_user):
        return HttpResponseForbidden(
            "Tu ne peux pas gérer une conversation sans amitié acceptée."
        )

    state, _ = ConversationState.objects.get_or_create(
        user=request.user, peer=other_user, group=None
    )
    state.cleared_at = timezone.now()
    state.save(update_fields=['cleared_at', 'updated_at'])
    return _message_action_response(
        request, success=True, message='Discussion effacée pour toi uniquement.',
        extra={'cleared': True}, redirect_url=reverse('inbox')
    )


@login_required
@active_account_required
@require_POST
def clear_group_conversation(request, group_id):
    group = get_object_or_404(ChatGroup, pk=group_id)
    if not active_group_membership(group, request.user):
        return HttpResponseForbidden('Accès refusé.')
    state, _ = ConversationState.objects.get_or_create(
        user=request.user, group=group, peer=None
    )
    state.cleared_at = timezone.now()
    state.save(update_fields=['cleared_at', 'updated_at'])
    return _message_action_response(
        request, success=True, message='Discussion effacée pour toi uniquement.',
        extra={'cleared': True}, redirect_url=reverse('inbox')
    )


@login_required
@active_account_required
def message_attachment_preview(request, message_id):
    message = get_object_or_404(Message.objects.select_related('group'), pk=message_id)
    if not _user_can_access_message(message, request.user):
        return HttpResponseForbidden('Accès refusé.')
    if MessageHiddenForUser.objects.filter(message=message, user=request.user).exists():
        return HttpResponseForbidden('Ce message est masqué dans ton historique.')
    if message.expires_at and message.expires_at <= timezone.now():
        purge_expired_messages(Message.objects.filter(pk=message.pk))
        raise Http404('Cette pièce jointe a expiré.')
    if not message.attachment:
        raise Http404('Aucune pièce jointe.')
    return serve_protected_file(message.attachment, as_attachment=False)


# ==========================================================
# NOTIFICATIONS
# ==========================================================

# ==========================================================
# AFFICHER LE CENTRE DE NOTIFICATIONS
# ==========================================================

@login_required
def notification_list(request):

    # Enregistrer l'activité de l'utilisateur.
    track_activity(request.user)

    # Récupérer les notifications de l'utilisateur connecté.
    notifications_queryset = request.user.notifications.select_related(
        'actor',
        'article',
        'comment__article',
        'group_invitation__group'
    ).order_by('-created_at')

    # Compter les notifications non lues.
    unread_notifications_count = request.user.notifications.filter(
        is_read=False
    ).count()

    # Pagination : 20 notifications par page.
    paginator = Paginator(
        notifications_queryset,
        20
    )

    page_obj = paginator.get_page(
        request.GET.get('page')
    )

    # L'ouverture du centre ne marque aucune notification comme lue.
    return render(
        request,
        'accounts/notifications.html',
        {
            'notifications': page_obj.object_list,
            'page_obj': page_obj,
            'unread_notifications_count': unread_notifications_count,
        }
    )


# ==========================================================
# OUVRIR UNE NOTIFICATION ET LA MARQUER COMME LUE
# ==========================================================

@login_required
@active_account_required
@require_POST
def open_notification(request, notification_id):

    notification = get_object_or_404(
        Notification.objects.select_related(
            'actor',
            'article',
            'comment__article',
            'group_invitation__group'
        ),
        id=notification_id,
        recipient=request.user
    )

    # Seule la notification sélectionnée passe à l'état lu.
    if not notification.is_read:
        notification.is_read = True
        notification.save(update_fields=['is_read'])

    # Conserve la page de pagination courante pour les notifications
    # qui restent dans le centre (notamment les invitations de groupe).
    page_number = request.POST.get('page', '1')
    if not page_number.isdigit() or int(page_number) < 1:
        page_number = '1'
    notifications_url = reverse('notifications')
    if page_number != '1':
        notifications_url = f"{notifications_url}?page={page_number}"
    notification_anchor_url = (
        f"{notifications_url}#notification-{notification.id}"
    )

    # Les invitations restent accessibles dans le centre afin
    # de permettre l'acceptation ou le refus depuis leur carte.
    if notification.group_invitation_id:
        return redirect(notification_anchor_url)

    # Un clic sur un commentaire ouvre sa publication au bon endroit.
    if notification.comment_id:
        article = get_visible_article(
            request,
            notification.comment.article_id
        )
        article_url = reverse(
            'article_detail',
            kwargs={'article_id': article.id}
        )
        return redirect(f"{article_url}#comment-{notification.comment_id}")

    # Les événements liés à une publication respectent sa visibilité.
    if notification.article_id:
        article = get_visible_article(request, notification.article_id)
        return redirect(
            'article_detail',
            article_id=article.id
        )

    # Les demandes d'amitié sont traitées dans l'espace Amis.
    if notification.notification_type == 'friend_request':
        return redirect('friends')

    # Une notification de message ouvre la conversation avec l'expéditeur.
    if notification.notification_type == 'message' and notification.actor_id:
        return redirect(
            'private_conversation',
            username=notification.actor.username
        )

    # Les abonnements et acceptations d'amitié renvoient au profil concerné.
    if (
        notification.notification_type in {'follow', 'friend_accepted'}
        and notification.actor_id
    ):
        return redirect(
            'public_profile',
            username=notification.actor.username
        )

    # Repli pour les notifications administratives ou générales.
    return redirect(notification_anchor_url)


# ==========================================================
# MARQUER TOUTES LES NOTIFICATIONS COMME LUES
# ==========================================================

@login_required
@active_account_required
@require_POST
def mark_all_notifications_read(request):

    request.user.notifications.filter(
        is_read=False
    ).update(is_read=True)

    messages.success(
        request,
        "Toutes tes notifications ont été marquées comme lues."
    )

    return redirect('notifications')


# ==========================================================
# ÉCRIRE À L'ADMINISTRATEUR
# ==========================================================

@login_required
@active_account_required
@require_POST
def send_support_message(request):

    content = request.POST.get('content', '').strip()

    if content:

        # Enregistre le message envoyé par l'utilisateur.
        SupportMessage.objects.create(
            user=request.user,
            sender=request.user,
            content=content
        )

    return redirect('support_conversation')


# ==========================================================
# CONVERSATION AVEC L'ADMINISTRATEUR
# ==========================================================

@login_required
@active_account_required
def support_conversation(request):

    track_activity(request.user)

    support_messages = SupportMessage.objects.filter(
        user=request.user
    ).select_related('sender').order_by('created_at')

    # Marque comme lus les messages écrits par les administrateurs.
    support_messages.filter(
        sender__is_staff=True,
        is_read=False
    ).update(is_read=True)

    return render(request, 'accounts/support.html', {
        'support_messages': support_messages
    })


# ==========================================================
# ADMIN : TABLEAU DE BORD PERSONNALISÉ
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
def admin_dashboard(request):

    # Statistiques principales.
    total_users = User.objects.count()
    total_articles = Article.objects.count()
    total_likes = Like.objects.count()
    total_comments = Comment.objects.count()
    total_groups = ChatGroup.objects.count()
    total_messages = Message.objects.count()

    # Toutes les publications de la communauté.
    articles = Article.objects.filter(
        visibility='public'
    ).select_related(
        'author'
    ).order_by('-created_at')

    # Tous les groupes avec leurs statistiques.
    groups = ChatGroup.objects.select_related(
        'creator'
    ).annotate(
        members_count=Count('memberships', distinct=True),
        messages_count=Count('messages', distinct=True)
    ).order_by('-created_at')

    # Temps total enregistré.
    total_activity_seconds = 0

    for session in ActivitySession.objects.all().only(
        'started_at', 'last_seen', 'ended_at'
    ):
        end_time = session.ended_at or session.last_seen

        if end_time and session.started_at:
            total_activity_seconds += max(
                0, int((end_time - session.started_at).total_seconds())
            )

    # Classement des utilisateurs selon leurs J'aime reçus.
    top_users = User.objects.annotate(
        received_likes=Count(
            'articles__likes',
            distinct=True
        )
    ).order_by('-received_likes')[:10]

    # Publications les plus populaires.
    top_articles = Article.objects.filter(
        visibility='public'
    ).annotate(
        total_likes=Count('likes', distinct=True)
    ).order_by('-total_likes')[:10]

    # Derniers signalements non traités, tous types de contenus confondus.
    reports = ContentReport.objects.filter(
        is_resolved=False
    ).select_related(
        'reporter',
        'article',
        'article__author',
        'comment',
        'comment__user',
        'profile',
        'profile__user'
    ).order_by('-created_at')[:20]

    # Derniers messages envoyés au support.
    support_messages = SupportMessage.objects.filter(
        sender__is_staff=False
    ).select_related('user').order_by('-created_at')[:20]

    return render(request, 'accounts/admin_dashboard.html', {
        'total_users': total_users,
        'total_articles': total_articles,
        'total_likes': total_likes,
        'total_comments': total_comments,
        'total_groups': total_groups,
        'total_messages': total_messages,
        'total_activity_seconds': total_activity_seconds,
        'top_users': top_users,
        'top_articles': top_articles,
        'reports': reports,
        'support_messages': support_messages,
        'articles': articles,
        'groups': groups,
    })


# ==========================================================
# ADMIN : BLOQUER UNE PUBLICATION
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
@require_POST
def admin_block_article(request, article_id):

    article = get_object_or_404(Article, id=article_id, visibility='public')

        # Récupère et nettoie le motif du blocage.
    reason = request.POST.get('reason', '').strip()

    # Utilise un motif par défaut si le champ est vide.
    if not reason:
        reason = 'Publication bloquée par l’administration.'

    # Vérifie la longueur maximale du motif.
    if len(reason) > 1000:
        messages.error(
            request,
            "Le motif de blocage ne doit pas dépasser 1 000 caractères."
        )
        return redirect('admin_dashboard')

    # Bloque la publication et enregistre le motif.
    article.is_blocked = True
    article.block_reason = reason

    article.save(update_fields=['is_blocked', 'block_reason'])

    log_admin_action(
        request.user,
        'BLOCK_ARTICLE',
        article,
        f"Publication bloquée. Motif : {article.block_reason}"
    )

    notify(
        article.author,
        request.user,
        'moderation',
        "Votre publication a été bloquée par l'administration.",
        article
    )

    return redirect('admin_dashboard')

# ==========================================================
# FONCTION : DÉBLOQUER UNE PUBLICATION
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
@require_POST
def admin_unblock_article(request, article_id):
    """Rétablit une publication précédemment bloquée."""

    article = get_object_or_404(Article, id=article_id)

    if not article.is_blocked:
        messages.info(request, "Cette publication n'est pas bloquée.")
        return redirect('admin_articles')

    article.is_blocked = False
    article.block_reason = ''

    article.save(update_fields=['is_blocked', 'block_reason'])

    log_admin_action(
        request.user,
        'UNBLOCK_ARTICLE',
        article,
        'Publication débloquée et rétablie.'
    )

    notify(
        article.author,
        request.user,
        'moderation',
        "Votre publication a été rétablie par l'administration.",
        article
    )

    messages.success(request, "La publication a été débloquée.")

    return redirect('admin_articles')

# ==========================================================
# FONCTION : ENREGISTRER UNE ACTION ADMINISTRATIVE
# ==========================================================

def log_admin_action(actor, action, target, details=''):
    """
    Enregistre une action sensible réalisée par un administrateur.
    """

    AuditLog.objects.create(
        actor=actor,
        action=action,
        target_type=target.__class__.__name__,
        target_id=str(target.pk),
        target_label=str(target),
        details=details
    )


# ==========================================================
# ADMIN : INVALIDER LES SESSIONS D'UN UTILISATEUR
# ==========================================================

def invalidate_user_sessions(user):
    """
    Supprime toutes les sessions actives appartenant
    à l'utilisateur indiqué.
    """

    active_sessions = Session.objects.filter(
        expire_date__gt=timezone.now()
    )

    for session in active_sessions:
        session_data = session.get_decoded()

        if str(session_data.get('_auth_user_id')) == str(user.pk):
            session.delete()


# ==========================================================
# ADMIN : DÉSACTIVER UN COMPTE UTILISATEUR
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
@require_POST
def admin_deactivate_user(request, user_id):
    """Désactive un compte et invalide ses sessions."""

    target = get_object_or_404(User, id=user_id)

    # Protection des comptes administrateurs et du compte connecté.
    if target.is_staff or target.is_superuser or target == request.user:
        messages.error(
            request,
            "La désactivation de ce compte n'est pas autorisée."
        )
        return redirect('admin_users')

    if not target.is_active:
        messages.info(request, "Ce compte est déjà désactivé.")
        return redirect('admin_users')

    target.is_active = False
    target.save(update_fields=['is_active'])

    # Déconnexion de toutes les sessions de cet utilisateur.
    invalidate_user_sessions(target)

    log_admin_action(
        request.user,
        'DEACTIVATE_USER',
        target,
        'Compte utilisateur désactivé et sessions invalidées.'
    )

    messages.success(
        request,
        f"Le compte de {target.username} a été désactivé."
    )

    return redirect('admin_users')


# ==========================================================
# PROMOTION D'UN UTILISATEUR AU RÔLE ADMINISTRATEUR
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
@require_POST
def admin_promote_user(request, user_id):
    """Accorde les droits administrateur Brigi + Chat."""

    target = get_object_or_404(User, id=user_id)

    # Empêche de modifier son propre rôle.
    if target == request.user:
        messages.error(
            request,
            "Tu ne peux pas modifier ton propre rôle."
        )
        return redirect('admin_users')

    # Empêche de promouvoir un compte désactivé.
    if not target.is_active:
        messages.error(
            request,
            "Impossible de promouvoir un compte désactivé."
        )
        return redirect('admin_users')

    # Évite une promotion inutile d'un compte déjà privilégié.
    if target.is_staff or target.is_superuser:
        messages.info(
            request,
            "Cet utilisateur possède déjà des droits administrateur."
        )
        return redirect('admin_users')

    # Accorde uniquement les droits nécessaires
    # à l'administration personnalisée de Brigi + Chat.
    target.is_staff = True

    # Enregistre réellement le changement en base de données.
    target.save(update_fields=['is_staff'])

    # Conserve une trace de cette opération.
    log_admin_action(
        request.user,
        'PROMOTE_ADMIN',
        target,
        'Utilisateur promu au rôle administrateur Brigi + Chat.'
    )

    messages.success(
        request,
        f"{target.username} possède maintenant les droits administrateur."
    )

    return redirect('admin_users')


# ==========================================================
# ADMIN : SUPPRIMER UN COMPTE UTILISATEUR
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
@require_POST
def admin_delete_user(request, user_id):
    """Supprime définitivement un compte utilisateur."""

    target = get_object_or_404(User, id=user_id)

    # Protection des comptes administrateurs et du compte connecté.
    if target.is_staff or target.is_superuser or target == request.user:
        messages.error(
            request,
            "La suppression de ce compte n'est pas autorisée."
        )
        return redirect('admin_users')

    username = target.username

    # Enregistre l'action avant la suppression du compte.
    log_admin_action(
        request.user,
        'DELETE_USER',
        target,
        f"Suppression définitive du compte {username}."
    )

    # Invalide les sessions avant la suppression.
    invalidate_user_sessions(target)

    # Supprime le compte et les données liées selon les relations définies.
    target.delete()

    messages.success(
        request,
        f"Le compte {username} a été supprimé définitivement."
    )

    return redirect('admin_users')

# ==========================================================
# ADMIN : RÉACTIVER UN COMPTE DÉSACTIVÉ
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
@require_POST
def admin_reactivate_user(request, user_id):
    """Réactive un compte précédemment désactivé."""

    target = get_object_or_404(User, id=user_id)

    # Protection des comptes administrateurs et du compte connecté.
    if target.is_staff or target.is_superuser or target == request.user:
        messages.error(
            request,
            "La réactivation de ce compte n'est pas autorisée."
        )
        return redirect('admin_users')

    if target.is_active:
        messages.info(request, "Ce compte est déjà actif.")
        return redirect('admin_users')

    # Réactive le compte utilisateur.
    target.is_active = True
    target.save(update_fields=['is_active'])

    # Enregistre la réactivation dans le journal d'audit.
    log_admin_action(
        request.user,
        'REACTIVATE_USER',
        target,
        'Compte utilisateur réactivé par l’administration.'
    )

    messages.success(
        request,
        f"Le compte de {target.username} a été réactivé."
    )

    return redirect('admin_users')


# ==========================================================
# ADMIN : SUSPENDRE TEMPORAIREMENT UN UTILISATEUR
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
@require_POST
def admin_suspend_user(request, user_id):

    target = get_object_or_404(User, id=user_id)

    # Empêche de suspendre un administrateur,
    # un superutilisateur ou son propre compte.
    if (
        target.is_staff
        or target.is_superuser
        or target == request.user
    ):
        return HttpResponseForbidden("Action interdite sur ce compte.")

    profile, created = Profile.objects.get_or_create(user=target)

    # Durée de suspension exprimée en jours.
    try:
        days = int(request.POST.get('days', '1'))
    except ValueError:
        days = 1

    # Limite la durée à une période raisonnable.
    days = max(1, min(days, 365))

    profile.suspended_until = timezone.now() + timedelta(days=days)
    profile.suspension_reason = request.POST.get('reason', '').strip()

    profile.save()

    log_admin_action(
        request.user,
        'SUSPEND_USER',
        target,
        f"Durée : {days} jour(s). Motif : {profile.suspension_reason}"
    )

    notify(
        target,
        request.user,
        'warning',
        "Votre compte a été temporairement suspendu."
    )

    return redirect('admin_dashboard')


# ==========================================================
# ADMINISTRATION : RÉACTIVER UN UTILISATEUR
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
@require_POST
def admin_unsuspend_user(request, user_id):
    user = get_object_or_404(User, id=user_id)

    if user.is_staff or user.is_superuser or user == request.user:
        messages.error(request, "Cette opération n'est pas autorisée.")
        return redirect('admin_users')

    profile, _ = Profile.objects.get_or_create(user=user)
    profile.suspended_until = None
    profile.suspension_reason = ''
    profile.save(update_fields=['suspended_until', 'suspension_reason'])

    log_admin_action(
        request.user,
        'UNSUSPEND_USER',
        user,
        'Suspension temporaire levée.'
    )
    messages.success(
        request,
        f"Le compte de {user.username} a été réactivé."
    )

    return redirect('admin_users')


# ==========================================================
# ADMIN : ENVOYER UN AVERTISSEMENT
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
@require_POST
def admin_warn_user(request, user_id):

    target = get_object_or_404(User, id=user_id)

    reason = request.POST.get('reason', '').strip()

    if reason:
        notify(
            target,
            request.user,
            'warning',
            f"Avertissement de l'administration : {reason}"
        )

        log_admin_action(
            request.user,
            'WARN_USER',
            target,
            f"Avertissement envoyé. Motif : {reason}"
        )

    return redirect('admin_dashboard')


# ==========================================================
# ADMIN : RÉPONDRE À UN UTILISATEUR
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
@require_POST
def admin_reply_support(request, user_id):

    target = get_object_or_404(User, id=user_id)

    content = request.POST.get('content', '').strip()

    if content:
        SupportMessage.objects.create(
            user=target,
            sender=request.user,
            content=content
        )

    return redirect('admin_dashboard')


# ==========================================================
# ADMIN : CONSULTER LES SIGNALEMENTS
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
def admin_reports(request):
    """
    Affiche les signalements avec leurs trois statuts.
    """

    status_filter = request.GET.get('status', 'pending')

    reports = ContentReport.objects.select_related(
        'reporter',
        'article',
        'article__author',
        'comment',
        'comment__user',
        'profile',
        'profile__user'
    ).order_by('-created_at')

    if status_filter in ('pending', 'resolved', 'rejected'):
        reports = reports.filter(status=status_filter)
    else:
        status_filter = 'all'

    paginator = Paginator(reports, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'accounts/admin_reports.html', {
        'page_obj': page_obj,
        'status_filter': status_filter,
    })



# ==========================================================
# ADMIN : TRAITER OU REJETER UN SIGNALEMENT
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
@require_POST
def admin_resolve_report(request, report_id):
    """Traite ou rejette un signalement."""

    # Récupère le signalement demandé.
    report = get_object_or_404(ContentReport, id=report_id)

    # Empêche de traiter plusieurs fois un signalement fermé.
    if report.status != 'pending':
        messages.info(
            request,
            "Ce signalement a déjà été traité."
        )
        return redirect('admin_reports')

    # Récupère et valide l'action demandée.
    action = request.POST.get('action', 'resolved').strip()

    if action not in ('resolved', 'rejected'):
        messages.error(
            request,
            "Action de modération invalide."
        )
        return redirect('admin_reports')

    # Récupère la note interne de modération.
    moderation_note = request.POST.get(
        'moderation_note',
        ''
    ).strip()

    # Limite la note à 2 000 caractères.
    if len(moderation_note) > 2000:
        messages.error(
            request,
            "La note de modération ne peut pas dépasser 2 000 caractères."
        )
        return redirect('admin_reports')

    # Met à jour le statut du signalement.
    report.status = action

    # Maintient la compatibilité avec l'ancien indicateur.
    # Un signalement traité ou rejeté n'est plus en attente.
    report.is_resolved = True

    # Enregistre la note interne de l'administrateur.
    report.moderation_note = moderation_note

    # Sauvegarde uniquement les champs modifiés.
    report.save(update_fields=[
        'status',
        'is_resolved',
        'moderation_note',
    ])

    # Enregistre la décision dans le journal d'audit.
    log_admin_action(
        request.user,
        'RESOLVE_REPORT' if action == 'resolved' else 'REJECT_REPORT',
        report,
        f"Signalement {action}. Note : {moderation_note}"
    )

    # Informe l'administrateur du résultat.
    if action == 'resolved':
        messages.success(
            request,
            "Le signalement a été marqué comme traité."
        )
    else:
        messages.success(
            request,
            "Le signalement a été rejeté."
        )

    return redirect('admin_reports')


# ==========================================================
# ENVOYER DES SIGNALEMENTS
# ==========================================================

REPORT_MAX_LENGTH = 500


def validate_report_fields(request):
    """Récupère et valide le motif et les précisions du signalement."""
    reason = request.POST.get('reason', '').strip()
    details = request.POST.get('details', '').strip()

    if not reason:
        return None, None, "Le motif du signalement est obligatoire."

    if len(reason) > REPORT_MAX_LENGTH:
        return None, None, "Le motif ne peut pas dépasser 500 caractères."

    if len(details) > REPORT_MAX_LENGTH:
        return None, None, "Les précisions ne peuvent pas dépasser 500 caractères."

    return reason, details, None


@login_required
@active_account_required
@require_POST
def report_article(request, article_id):
    """Signaler une publication publique."""
    article = get_visible_article(request, article_id)

    if article.visibility != 'public':
        return HttpResponseForbidden(
            "Une publication privée ne peut pas être signalée."
        )

    if article.author_id == request.user.pk:
        return HttpResponseForbidden(
            "Vous ne pouvez pas signaler votre propre publication."
        )

    reason, details, error = validate_report_fields(request)

    if error:
        messages.error(request, error)
        return redirect('article_detail', article_id=article.id)

    report, created = ContentReport.objects.get_or_create(
        reporter=request.user,
        article=article,
        defaults={
            'reason': reason,
            'details': details,
        }
    )

    if created:
        messages.success(request, "Votre signalement a été transmis.")
    else:
        messages.info(request, "Vous avez déjà signalé cette publication.")

    return redirect('article_detail', article_id=article.id)


@login_required
@active_account_required
@require_POST
def report_comment(request, comment_id):
    """Signaler un commentaire ou une réponse publique."""
    comment = get_object_or_404(
        Comment.objects.select_related('article', 'user'),
        id=comment_id,
        article__is_published=True,
        article__is_blocked=False
    )

    article = comment.article

    if article.visibility != 'public':
        raise Http404("Commentaire introuvable.")

    if comment.user_id == request.user.pk:
        return HttpResponseForbidden(
            "Vous ne pouvez pas signaler votre propre commentaire."
        )

    reason, details, error = validate_report_fields(request)

    if error:
        messages.error(request, error)
        return redirect(
            reverse('article_detail', args=[article.id]) + '#comments'
        )

    report, created = ContentReport.objects.get_or_create(
        reporter=request.user,
        comment=comment,
        defaults={
            'reason': reason,
            'details': details,
        }
    )

    if created:
        messages.success(request, "Votre signalement a été transmis.")
    else:
        messages.info(request, "Vous avez déjà signalé ce commentaire.")

    return redirect(
        reverse('article_detail', args=[article.id]) + '#comment-' + str(comment.id)
    )


@login_required
@active_account_required
@require_POST
def report_profile(request, username):
    """Signaler le profil public d'un autre membre."""
    profile = get_object_or_404(
        Profile.objects.select_related('user'),
        user__username=username
    )

    if not profile.is_public:
        raise Http404("Profil introuvable.")

    if profile.user_id == request.user.pk:
        return HttpResponseForbidden(
            "Vous ne pouvez pas signaler votre propre profil."
        )

    reason, details, error = validate_report_fields(request)

    if error:
        messages.error(request, error)
        return redirect('public_profile', username=username)

    report, created = ContentReport.objects.get_or_create(
        reporter=request.user,
        profile=profile,
        defaults={
            'reason': reason,
            'details': details,
        }
    )

    if created:
        messages.success(request, "Votre signalement a été transmis.")
    else:
        messages.info(request, "Vous avez déjà signalé ce profil.")

    return redirect('public_profile', username=username)


# ==========================================================
# ADMIN : FICHE DÉTAILLÉE D'UN UTILISATEUR
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
def admin_user_detail(request, user_id):
    """
    Affiche les informations administratives d'un membre :
    profil, publications, commentaires et signalements.
    """

    target = get_object_or_404(
        User.objects.select_related('profile'),
        id=user_id
    )

    # Publications créées par cet utilisateur.
    articles = Article.objects.filter(
        author=target
    ).order_by('-created_at')

    # Commentaires créés par cet utilisateur.
    comments = Comment.objects.filter(
        user=target
    ).select_related(
        'article'
    ).order_by('-created_at')

    # Signalements reçus concernant son profil.
    profile_reports = ContentReport.objects.filter(
        profile__user=target
    ).select_related(
        'reporter'
    ).order_by('-created_at')

    # Signalements concernant ses publications.
    article_reports = ContentReport.objects.filter(
        article__author=target
    ).select_related(
        'reporter',
        'article'
    ).order_by('-created_at')

    # Signalements concernant les commentaires de cet utilisateur.
    comment_reports = ContentReport.objects.filter(
        comment__user=target
    ).select_related(
        'reporter',
        'comment',
        'article'
    ).order_by('-created_at')

    return render(
        request,
        'accounts/admin_user_detail.html',
        {
            'target_user': target,
            'target_profile': target.profile,
            'articles': articles,
            'comments': comments,
            'profile_reports': profile_reports,
            'article_reports': article_reports,
            'comment_reports': comment_reports,
        }
    )

# ==========================================================
# ADMINISTRATION : GESTION DES UTILISATEURS
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
def admin_users(request):
    search_query = request.GET.get('q', '').strip()

    users = User.objects.select_related('profile').order_by('-date_joined')

    # Recherche par nom d'utilisateur, e-mail, prénom ou nom.
    if search_query:
        users = users.filter(
            Q(username__icontains=search_query) |
            Q(email__icontains=search_query) |
            Q(first_name__icontains=search_query) |
            Q(last_name__icontains=search_query)
        )

    # Pagination : 15 utilisateurs par page.
    paginator = Paginator(users, 15)
    page_obj = paginator.get_page(request.GET.get('page'))

    # Prépare les données attendues par le template.
    user_rows = [
        {
            'user': user,
            'profile': user.profile,
        }
        for user in page_obj.object_list
    ]

    return render(request, 'accounts/admin_users.html', {
        'user_rows': user_rows,
        'page_obj': page_obj,
        'search_query': search_query,
    })

# ==========================================================
# ADMINISTRATION : PARAMÈTRES GÉNÉRAUX
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
def admin_settings(request):

    # Récupère la configuration ou la crée si elle n'existe pas.
    config, created = SiteSetting.objects.get_or_create(
        singleton_key=True
    )

    if request.method == 'POST':

        # Vérifie la valeur transmise par le formulaire.
        action = request.POST.get('password_recovery', '')

        if action not in ('enable', 'disable'):
            messages.error(request, "Action invalide.")
            return redirect('admin_settings')

        new_value = action == 'enable'

        # Enregistre uniquement si le réglage a changé.
        if config.password_recovery_enabled != new_value:

            config.password_recovery_enabled = new_value
            config.save()

            state = "activée" if new_value else "désactivée"

            log_admin_action(
                request.user,
                'UPDATE_SITE_SETTINGS',
                config,
                f"Récupération du mot de passe {state}."
            )

            messages.success(
                request,
                f"Récupération du mot de passe {state}."
            )

        return redirect('admin_settings')

    return render(
        request,
        'accounts/admin_settings.html',
        {'config': config}
    )

# ==========================================================
# ADMINISTRATION : JOURNAL DES ACTIONS
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
def admin_audit_logs(request):
    """Affiche le journal des actions administratives."""

    search_query = request.GET.get('q', '').strip()

    logs = AuditLog.objects.select_related(
        'actor'
    ).order_by('-created_at')

    # Recherche dans les actions, les administrateurs et les cibles.
    if search_query:
        logs = logs.filter(
            Q(action__icontains=search_query)
            | Q(target_type__icontains=search_query)
            | Q(target_id__icontains=search_query)
            | Q(target_label__icontains=search_query)
            | Q(details__icontains=search_query)
            | Q(actor__username__icontains=search_query)
        )

    # Pagination : 20 événements par page.
    paginator = Paginator(logs, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'accounts/admin_audit_logs.html',
        {
            'page_obj': page_obj,
            'query': search_query,
        }
    )

# ==========================================================
# FONCTION : LISTE DES COMMENTAIRES À MODÉRER
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
def admin_comments(request):
    """Affiche les commentaires pour la modération administrative."""

    query = request.GET.get('q', '').strip()

    comments = Comment.objects.select_related(
        'user',
        'article',
        'article__author'
    ).order_by('-created_at')

    if query:
        comments = comments.filter(
            Q(content__icontains=query)
            | Q(user__username__icontains=query)
            | Q(article__title__icontains=query)
        )

    paginator = Paginator(comments, 20)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(
        request,
        'accounts/admin_comments.html',
        {
            'page_obj': page_obj,
            'query': query,
        }
    )


# ==========================================================
# FONCTION : MODÉRER UN COMMENTAIRE
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
@require_POST
def admin_delete_comment(request, comment_id):
    """Masque un commentaire par décision administrative."""

    comment = get_object_or_404(Comment, id=comment_id)

    if comment.is_deleted:
        messages.info(request, "Ce commentaire est déjà supprimé.")
        return redirect('admin_comments')

    comment.is_deleted = True
    comment.content = "Commentaire supprimé par la modération."

    comment.save(update_fields=['is_deleted', 'content'])

    log_admin_action(
        request.user,
        'MODERATE_COMMENT',
        comment,
        f"Commentaire masqué. Auteur : {comment.user.username}. "
        f"Publication : {comment.article.title}."
    )

    messages.success(request, "Le commentaire a été modéré.")

    return redirect('admin_comments')

# ==========================================================
# SÉCURISATION DES VALEURS EXPORTÉES EN CSV
# ==========================================================

def safe_csv_value(value):
    """
    Empêche l'interprétation des données utilisateur
    comme des formules lors de l'ouverture d'un CSV.
    """

    # Convertit la valeur en texte.
    value = '' if value is None else str(value)

    # Protège les caractères pouvant déclencher une formule.
    if value.startswith(('=', '+', '-', '@', '\t', '\r', '\n')):
        value = "'" + value

    return value

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
def admin_export_users_csv(request):
    """Exporte les informations non sensibles des utilisateurs en CSV."""

    # Prépare la réponse HTTP pour le téléchargement.
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = (
        'attachment; filename="brigi_utilisateurs.csv"'
    )

    # Ajoute le BOM pour la compatibilité avec Excel.
    response.write('\ufeff')

    # Initialise le générateur CSV.
    writer = csv.writer(response, delimiter=';')

    # Écrit les en-têtes des colonnes.
    writer.writerow([
        'Identifiant',
        'Nom utilisateur',
        'Adresse email',
        'Prénom',
        'Nom',
        "Date d'inscription",
        'Compte actif',
        'Administrateur',
    ])

    # Récupère les utilisateurs par ordre alphabétique.
    users = User.objects.all().order_by('username')

    # Exporte chaque utilisateur en sécurisant les valeurs.
    for user in users:
        writer.writerow([
            safe_csv_value(user.pk),
            safe_csv_value(user.username),
            safe_csv_value(user.email),
            safe_csv_value(user.first_name),
            safe_csv_value(user.last_name),
            safe_csv_value(
                user.date_joined.strftime('%d/%m/%Y %H:%M')
                if user.date_joined else ''
            ),
            safe_csv_value('Oui' if user.is_active else 'Non'),
            safe_csv_value('Oui' if user.is_staff else 'Non'),
        ])

    return response



@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
def admin_export_articles_csv(request):
    """Exporte les informations des publications en CSV."""

    # Prépare le fichier CSV à télécharger.
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = (
        'attachment; filename="brigi_publications.csv"'
    )

    # Ajoute le BOM pour faciliter l'ouverture dans Excel.
    response.write('\ufeff')

    writer = csv.writer(response, delimiter=';')

    # Écrit les en-têtes du fichier CSV.
    writer.writerow([
        'Identifiant',
        'Auteur',
        'Titre',
        'Contenu',
        'Visibilité',
        'Publiée',
        'Bloquée',
        'Motif du blocage',
        'Date de création',
    ])

    # Récupère les publications avec leurs auteurs.
    articles = Article.objects.select_related(
        'author'
    ).order_by('-created_at')

    # Exporte chaque publication en sécurisant les valeurs.
    for article in articles:
        writer.writerow([
            safe_csv_value(article.pk),
            safe_csv_value(article.author.username),
            safe_csv_value(article.title),
            safe_csv_value(article.content),
            safe_csv_value(article.visibility),
            safe_csv_value('Oui' if article.is_published else 'Non'),
            safe_csv_value('Oui' if article.is_blocked else 'Non'),
            safe_csv_value(article.block_reason),
            safe_csv_value(
                article.created_at.strftime('%d/%m/%Y %H:%M')
                if article.created_at else ''
            ),
        ])

    return response


# ==========================================================
# ADMINISTRATION : GESTION DES PUBLICATIONS
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
def admin_articles(request):

    # Récupération des paramètres de recherche et de filtrage.
    search_query = request.GET.get('q', '').strip()
    status_filter = request.GET.get('etat', 'all')

    # Récupération des publications avec leurs statistiques.
    articles = Article.objects.filter(
        visibility='public'
    ).select_related(
        'author'
    ).annotate(
        total_likes=Count('likes', distinct=True),
        total_comments=Count('comments', distinct=True),
        total_views=Count('views', distinct=True),
        total_shares=Count('shares', distinct=True)
    )

    # Recherche par titre, contenu ou auteur.
    if search_query:
        articles = articles.filter(
            Q(title__icontains=search_query) |
            Q(content__icontains=search_query) |
            Q(author__username__icontains=search_query)
        )

    # Filtrage selon l'état des publications.
    if status_filter == 'visible':
        articles = articles.filter(
            is_blocked=False,
            is_published=True
        )

    elif status_filter == 'blocked':
        articles = articles.filter(
            is_blocked=True
        )

    # Classement des plus récentes aux plus anciennes.
    articles = articles.order_by('-created_at')

    # Pagination : 10 publications par page.
    paginator = Paginator(articles, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'accounts/admin_articles.html', {
        'page_obj': page_obj,
        'search_query': search_query,
        'status_filter': status_filter,
    })


# ==========================================================
# ADMINISTRATION : GESTION DES GROUPES
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
def admin_groups(request):

    # Recherche facultative.
    search_query = request.GET.get('q', '').strip()

    # Récupère tous les groupes et leurs statistiques.
    groups = ChatGroup.objects.select_related(
        'creator'
    ).annotate(
        members_count=Count('memberships', distinct=True),
        messages_count=Count('messages', distinct=True)
    ).order_by('-created_at')

    # Filtre les résultats si une recherche est effectuée.
    if search_query:
        groups = groups.filter(
            Q(name__icontains=search_query) |
            Q(description__icontains=search_query) |
            Q(creator__username__icontains=search_query)
        )

    # Pagination : 15 groupes par page.
    paginator = Paginator(groups, 15)
    page_obj = paginator.get_page(request.GET.get('page'))

    return render(request, 'accounts/admin_groups.html', {
        'page_obj': page_obj,
        'search_query': search_query,
    })


# ==========================================================
# ADMINISTRATION : GESTION DE L'ASSISTANCE
# ==========================================================

@login_required(login_url='admin_login')
@user_passes_test(user_is_admin, login_url='admin_login')
def admin_support(request):
    search_query = request.GET.get('q', '').strip()

    support_messages = SupportMessage.objects.select_related(
        'user',
        'sender'
    ).order_by('-created_at')

    if search_query:
        support_messages = support_messages.filter(
            Q(user__username__icontains=search_query) |
            Q(sender__username__icontains=search_query) |
            Q(content__icontains=search_query)
        )

    return render(request, 'accounts/admin_support.html', {
        'support_messages': support_messages,
        'search_query': search_query,
    })

def hashtag_detail(request, hashtag_name):
    # Recherche le hashtag sans tenir compte des majuscules.
    hashtag = get_object_or_404(
        Hashtag,
        name=hashtag_name.strip().lstrip('#').casefold()
    )

    # Récupère les publications associées à ce hashtag.
    articles = Article.objects.filter(
        article_hashtags__hashtag=hashtag,
        is_published=True,
        is_blocked=False,
        visibility='public'
    ).select_related(
        'author'
    ).prefetch_related(
        'gallery_images'
    ).annotate(
        total_likes=Count('likes', distinct=True),
        total_comments=Count('comments', distinct=True),
        total_views=Count('views', distinct=True)
    )

    # Détermine si l'utilisateur connecté a aimé chaque publication.
    if request.user.is_authenticated:
        articles = articles.annotate(
            user_liked=Exists(
                Like.objects.filter(
                    article_id=OuterRef('pk'),
                    user_id=request.user.pk
                )
            )
        )
    else:
        articles = articles.annotate(
            user_liked=Value(False, output_field=BooleanField())
        )

    articles = articles.order_by('-created_at')

    return render(request, 'accounts/hashtag_detail.html', {
        'hashtag': hashtag,
        'articles': articles,
    })

# ==========================================================
# SUPPRESSION D'UN COMMENTAIRE
# ==========================================================

@login_required
@require_POST
def delete_comment(request, comment_id):

    # Vérification de la suspension du compte.
    if user_is_suspended(request.user):
        return HttpResponseForbidden("Compte suspendu.")

    # Seul l'auteur peut supprimer son commentaire.
    comment = get_object_or_404(
        Comment,
        id=comment_id,
        user=request.user
    )

    # Conservation de la hiérarchie des réponses.
    comment.is_deleted = True
    comment.content = "Commentaire supprimé"

    comment.save(
        update_fields=['is_deleted', 'content']
    )

    messages.success(request, "Commentaire supprimé.")

    return redirect(
        reverse('article_detail', args=[comment.article_id])
        + '#comments'
    )