
from django.urls import path
from . import views

urlpatterns = [
    # Accueil de l'application
    path('', views.home_view, name='accounts_home'),

    # Fil immersif plein écran
    path('decouverte/', views.discovery_view, name='discovery'),


    path('feed/mode/', views.update_feed_mode, name='update_feed_mode'),


    # Inscription, connexion et déconnexion
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('password/forgot/', views.password_reset_request, name='password_reset'),
    path('password/forgot/sent/', views.password_reset_done, name='password_reset_done'),
    path('password/reset/<uidb64>/<token>/', views.password_reset_confirm, name='password_reset_confirm'),
    path('password/reset/complete/', views.password_reset_complete, name='password_reset_complete'),
    path('password/change/', views.password_change, name='password_change'),
    path('logout/', views.logout_view, name='logout'),

    # changement de thème
    path('theme/change/', views.change_theme, name='change_theme'),
    path('theme/mode/', views.change_theme_mode, name='change_theme_mode'),

    # Publications
    path('article/create/', views.create_article, name='create_article'),
    path('article/<uuid:article_id>/edit/', views.edit_article, name='edit_article'),
    path('article/<uuid:article_id>/delete/', views.delete_article, name='delete_article'),
    path('article/<uuid:article_id>/', views.article_detail, name='article_detail'),
    # Affichage sécurisé de l'image d'une publication.
    path('article/<uuid:article_id>/image/', views.article_image, name='article_image'),
    path('article/<uuid:article_id>/images/<uuid:image_id>/', views.article_gallery_image, name='article_gallery_image'),
    path('article/<uuid:article_id>/images/<uuid:image_id>/download/', views.download_article_gallery_image, name='download_article_gallery_image'),
    path('article/<uuid:article_id>/comment/', views.add_comment, name='add_comment'),
    path('article/<uuid:article_id>/like/', views.toggle_like, name='toggle_like'),
    path('article/<uuid:article_id>/share/', views.share_article, name='share_article'),
    path('article/<uuid:article_id>/download/', views.download_article_media, name='download_article_media'),
    path('article/<uuid:article_id>/report/', views.report_article, name='report_article'),

    # Hashtags
    path('hashtag/<str:hashtag_name>/', views.hashtag_detail, name='hashtag_detail'),

    # Commentaires et réponses
    path('comment/<uuid:comment_id>/reply/', views.reply_comment, name='reply_comment'),
    # Suppression d'un commentaire par son auteur.
    path('comment/<uuid:comment_id>/delete/',views.delete_comment,name='delete_comment'),
    path('comment/<uuid:comment_id>/report/', views.report_comment, name='report_comment'),
    path('comment/<uuid:comment_id>/like/', views.toggle_comment_like, name='toggle_comment_like'),

    path('article/<uuid:article_id>/comments/',views.load_article_comments,name='load_article_comments'),
    path('article/<uuid:article_id>/engagement/',views.track_article_engagement,name='track_article_engagement'),

    # gérer les articles vidéos 
    path('article/<uuid:article_id>/video/',views.article_video,name='article_video'),

    # Profils et préférences
    path('profile/', views.my_profile, name='my_profile'),
    path('profile/<str:username>/report/', views.report_profile, name='report_profile'),
    path('profile/<str:username>/', views.public_profile, name='public_profile'),
    path('follow/<str:username>/toggle/', views.toggle_follow, name='toggle_follow'),
    path('theme/', views.change_theme, name='change_theme_legacy'),

    # Affichage contrôlé de la photo d'un profil.
    path('profile/<str:username>/photo/',views.profile_photo,name='profile_photo'),

    # Téléchargement contrôlé de la photo d'un profil.
    path('profile/<str:username>/photo/download/',views.download_profile_photo,name='download_profile_photo'),

    path('profile/<str:username>/followers/',views.profile_followers,name='profile_followers'),

    path('profile/<str:username>/following/', views.profile_following, name='profile_following'),

    # Statuts
    path('statuses/', views.status_list, name='status_list'),
    path('status/create/', views.create_status, name='create_status'),
    path('status/<uuid:status_id>/delete/', views.delete_status, name='delete_status'),
    path('status/<uuid:status_id>/media/', views.status_media, name='status_media'),
    path('status/<uuid:status_id>/view/', views.mark_status_viewed,name='mark_status_viewed'),

    path('presence/activity/', views.presence_activity, name='presence_activity'),
    path('presence/<str:username>/status/', views.presence_status, name='presence_status'),

    # Amis
    path('friends/', views.friends_view, name='friends'),
    path('friends/request/<str:username>/', views.send_friend_request, name='send_friend_request'),
    path('friends/respond/<uuid:request_id>/', views.respond_friend_request, name='respond_friend_request'),

    # Groupes
    path('groups/create/', views.create_group, name='create_group'),
    path('groups/<uuid:group_id>/', views.group_detail, name='group_detail'),
    path('groups/<uuid:group_id>/add/', views.add_group_member, name='add_group_member'),
    path('groups/invitations/<uuid:invitation_id>/respond/', views.respond_group_invitation, name='respond_group_invitation'),

    # Messagerie privée et groupes
    path('messages/', views.inbox_view, name='inbox'),
    path('messages/unread-count/', views.unread_messages_count, name='unread_messages_count'),
    
    path('messages/<str:username>/', views.private_conversation, name='private_conversation'),
    path('messages/<str:username>/poll/', views.poll_private_messages, name='poll_private_messages'),
    path('messages/<str:username>/send/', views.send_private_message, name='send_private_message'),
    path('messages/<str:username>/ephemeral-settings/', views.update_private_ephemeral_settings, name='update_private_ephemeral_settings'),
    path('groups/<uuid:group_id>/messages/send/', views.send_group_message, name='send_group_message'),
    path('groups/<uuid:group_id>/messages/poll/', views.poll_group_messages, name='poll_group_messages'),
    path('groups/<uuid:group_id>/ephemeral-settings/', views.update_group_ephemeral_settings, name='update_group_ephemeral_settings'),
    path('messages/<uuid:message_id>/attachment/', views.download_message_attachment,  name='download_message_attachment'),
    path('messages/<uuid:message_id>/read/', views.mark_message_read, name='mark_message_read'),
    path('messages/<uuid:message_id>/edit/', views.edit_message, name='edit_message'),
    path('messages/<uuid:message_id>/hide/', views.hide_message_for_me, name='hide_message_for_me'),
    path('messages/<uuid:message_id>/preview/', views.message_attachment_preview, name='message_attachment_preview'),
    path('messages/<str:username>/clear/', views.clear_private_conversation, name='clear_private_conversation'),
    path('groups/<uuid:group_id>/clear/', views.clear_group_conversation, name='clear_group_conversation'),
   

    # Notifications
    path('notifications/', views.notification_list, name='notifications'),
    path('notifications/<uuid:notification_id>/open/', views.open_notification, name='open_notification'),
    path('notifications/read-all/', views.mark_all_notifications_read, name='mark_all_notifications_read'),

    # Assistance et support
    path('support/send/', views.send_support_message, name='send_support_message'),
    path('support/conversation/', views.support_conversation, name='support_conversation'),

# Administration personnalisée
    
# ==========================================================
# ESPACE ADMINISTRATIF PRIVÉ DE BRIGI + CHAT
# ==========================================================
# Ce chemin personnalisé remplace les chemins classiques
# contenant le mot "admin" ou "administration".
#
# IMPORTANT :
# Le chemin personnalisé ne remplace pas les vérifications
# d'autorisations dans les vues.
# ==========================================================

# Tableau de bord administratif.
path(
    'gestion-privee-7k4m9x/',
    views.admin_dashboard,
    name='admin_dashboard'
),

path(
    'gestion-privee-7k4m9x/articles/<uuid:article_id>/unblock/',
    views.admin_unblock_article,
    name='admin_unblock_article'
),

# Bloquer une publication.
path(
    'gestion-privee-7k4m9x/article/<uuid:article_id>/block/',
    views.admin_block_article,
    name='admin_block_article'
),

# Suspendre temporairement un utilisateur.
path(
    'gestion-privee-7k4m9x/user/<uuid:user_id>/suspend/',
    views.admin_suspend_user,
    name='admin_suspend_user'
),

# Désactiver un compte utilisateur.
path(
    'gestion-privee-7k4m9x/user/<uuid:user_id>/deactivate/',
    views.admin_deactivate_user,
    name='admin_deactivate_user'
),

# Promouvoir un membre au rôle d'administrateur.
path(
    'gestion-privee-7k4m9x/user/<uuid:user_id>/promote/',
    views.admin_promote_user,
    name='admin_promote_user'
),

# Supprimer définitivement un compte utilisateur.
path(
    'gestion-privee-7k4m9x/user/<uuid:user_id>/delete/',
    views.admin_delete_user,
    name='admin_delete_user'
),

# Réactiver un compte désactivé.
path(
    'gestion-privee-7k4m9x/user/<uuid:user_id>/reactivate/',
    views.admin_reactivate_user,
    name='admin_reactivate_user'
),

path(
    'gestion-privee-7k4m9x/user/<uuid:user_id>/unsuspend/',
    views.admin_unsuspend_user,
    name='admin_unsuspend_user'
),

# Envoyer un avertissement à un utilisateur.
path(
    'gestion-privee-7k4m9x/user/<uuid:user_id>/warn/',
    views.admin_warn_user,
    name='admin_warn_user'
),

# Répondre à un utilisateur depuis le support.
path(
    'gestion-privee-7k4m9x/support/<uuid:user_id>/reply/',
    views.admin_reply_support,
    name='admin_reply_support'
),

# Consulter les signalements.
path(
    'gestion-privee-7k4m9x/reports/',
    views.admin_reports,
    name='admin_reports'
),

# Marquer un signalement comme traité.
path(
    'gestion-privee-7k4m9x/reports/<uuid:report_id>/resolve/',
    views.admin_resolve_report,
    name='admin_resolve_report'
),

path(
    'gestion-privee-7k4m9x/connexion/',
    views.admin_login_view,
    name='admin_login'
),


# Gestion des utilisateurs.
path(
    'gestion-privee-7k4m9x/users/',
    views.admin_users,
    name='admin_users'
),

# Consulter la fiche détaillée d'un utilisateur.
path(
    'gestion-privee-7k4m9x/user/<uuid:user_id>/',
    views.admin_user_detail,
    name='admin_user_detail'
),

# Gestion des publications.
path(
    'gestion-privee-7k4m9x/articles/',
    views.admin_articles,
    name='admin_articles'
),

path(
    'gestion-privee-7k4m9x/export/users/',
    views.admin_export_users_csv,
    name='admin_export_users_csv'
),
path(
    'gestion-privee-7k4m9x/export/articles/',
    views.admin_export_articles_csv,
    name='admin_export_articles_csv'
),

# Modération des commentaires.
path(
    'gestion-privee-7k4m9x/comments/',
    views.admin_comments,
    name='admin_comments'
),

path(
    'gestion-privee-7k4m9x/comments/<uuid:comment_id>/delete/',
    views.admin_delete_comment,
    name='admin_delete_comment'
),

# Journal des actions administratives.
path(
    'gestion-privee-7k4m9x/audit-logs/',
    views.admin_audit_logs,
    name='admin_audit_logs'
),

path(
    'gestion-privee-7k4m9x/parametres/',
    views.admin_settings,
    name='admin_settings'
),

# Gestion des groupes.
path(
    'gestion-privee-7k4m9x/groups/',
    views.admin_groups,
    name='admin_groups'
),

# Gestion de l'assistance.
path(
    'gestion-privee-7k4m9x/support/',
    views.admin_support,
    name='admin_support'
),

]
