
# ==========================================================
# TESTS DE SÉCURITÉ DE LA MESSAGERIE
# ==========================================================

import tempfile

from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from .models import (
    Profile,
    ChatGroup,
    GroupMembership,
    Message
)

from datetime import timedelta
from django.utils import timezone

# Modèle utilisateur utilisé par Django.
User = get_user_model()


class MessageAttachmentAccessTests(TestCase):

    def setUp(self):

        # Crée un dossier temporaire pour les fichiers des tests.
        # Les fichiers de test ne seront donc pas mélangés aux vrais médias.
        self.temp_media = tempfile.TemporaryDirectory()
        self.media_override = override_settings(
            MEDIA_ROOT=self.temp_media.name
        )
        self.media_override.enable()

        # Crée quatre utilisateurs différents.
        self.sender = User.objects.create_user(
            username='expediteur_test',
            password='TestPassword123!'
        )

        self.recipient = User.objects.create_user(
            username='destinataire_test',
            password='TestPassword123!'
        )

        self.member = User.objects.create_user(
            username='membre_groupe_test',
            password='TestPassword123!'
        )

        self.outsider = User.objects.create_user(
            username='exterieur_test',
            password='TestPassword123!'
        )

        # Garantit l'existence des profils.
        for user in (
            self.sender,
            self.recipient,
            self.member,
            self.outsider
        ):
            Profile.objects.get_or_create(user=user)

        # Crée un groupe dont l'expéditeur est le créateur.
        self.group = ChatGroup.objects.create(
            name='Groupe de test',
            description='Groupe destiné aux tests de sécurité.',
            creator=self.sender
        )

        # Ajoute un membre autorisé dans le groupe.
        GroupMembership.objects.create(
            group=self.group,
            user=self.member,
            role='member'
        )

        # Crée une pièce jointe pour un message privé.
        self.private_message = Message.objects.create(
            sender=self.sender,
            recipient=self.recipient,
            content='Message privé de test.',
            attachment=self.create_attachment('prive.txt')
        )

        # Crée une pièce jointe pour un message collectif.
        self.group_message = Message.objects.create(
            sender=self.sender,
            group=self.group,
            content='Message de groupe de test.',
            attachment=self.create_attachment('groupe.txt')
        )

    def tearDown(self):

        # Restaure la configuration normale des médias.
        self.media_override.disable()

        # Supprime les fichiers temporaires créés pendant les tests.
        self.temp_media.cleanup()

        super().tearDown()

    def create_attachment(self, filename):

        # Fabrique un faux fichier texte pour les tests.
        return SimpleUploadedFile(
            filename,
            b'Contenu fictif utilise pour les tests.',
            content_type='text/plain'
        )

    def download_url(self, message):

        # Construit l'adresse de téléchargement d'un message.
        return reverse(
            'download_message_attachment',
            kwargs={'message_id': message.id}
        )

    def assert_download_allowed(self, response):

        try:
            # Vérifie que le téléchargement est accepté.
            self.assertEqual(response.status_code, 200)

            # Vérifie que le serveur transmet le fichier en pièce jointe.
            self.assertIn(
                'attachment',
                response.get('Content-Disposition', '')
            )

        finally:
            # Ferme le fichier utilisé par FileResponse.
            # Indispensable pour permettre le nettoyage sous Windows.
            response.close()

    def test_anonymous_user_cannot_download(self):

        # Un visiteur non connecté ne doit pas télécharger le fichier.
        response = self.client.get(
            self.download_url(self.private_message)
        )

        self.assertEqual(response.status_code, 302)

    def test_private_message_sender_can_download(self):

        # L'expéditeur peut télécharger sa propre pièce jointe.
        self.client.force_login(self.sender)

        response = self.client.get(
            self.download_url(self.private_message)
        )

        self.assert_download_allowed(response)

    def test_private_message_recipient_can_download(self):

        # Le destinataire peut télécharger la pièce jointe reçue.
        self.client.force_login(self.recipient)

        response = self.client.get(
            self.download_url(self.private_message)
        )

        self.assert_download_allowed(response)

    def test_unrelated_user_cannot_download_private_message(self):

        # Un utilisateur étranger à la conversation doit être refusé.
        self.client.force_login(self.outsider)

        response = self.client.get(
            self.download_url(self.private_message)
        )

        self.assertEqual(response.status_code, 403)

    def test_group_member_can_download_attachment(self):

        # Un membre du groupe peut télécharger la pièce jointe.
        self.client.force_login(self.member)

        response = self.client.get(
            self.download_url(self.group_message)
        )

        self.assert_download_allowed(response)

    def test_non_member_cannot_download_group_attachment(self):

        # Un utilisateur extérieur au groupe doit être refusé.
        self.client.force_login(self.outsider)

        response = self.client.get(
            self.download_url(self.group_message)
        )

        self.assertEqual(response.status_code, 403)

    def test_suspended_user_cannot_download(self):

        # Récupère le profil de l'expéditeur.
        profile = Profile.objects.get(user=self.sender)

        # Définit une date de fin de suspension dans le futur.
        profile.suspended_until = timezone.now() + timedelta(hours=1)

        # Enregistre le véritable champ du modèle.
        profile.save(update_fields=['suspended_until'])

        # Connecte l'expéditeur.
        self.client.force_login(self.sender)

        # Tente de télécharger la pièce jointe.
        response = self.client.get(
            self.download_url(self.private_message)
        )

        # Un utilisateur suspendu doit recevoir un refus d'accès.
        self.assertEqual(response.status_code, 403)
