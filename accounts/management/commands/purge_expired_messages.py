from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import Message


class Command(BaseCommand):
    help = "Supprime les messages éphémères expirés et leurs pièces jointes."

    def handle(self, *args, **options):
        expired_messages = Message.objects.filter(
            expires_at__isnull=False,
            expires_at__lte=timezone.now()
        ).only('id', 'attachment')

        deleted_count = 0
        for message in expired_messages.iterator(chunk_size=200):
            if message.attachment:
                message.attachment.delete(save=False)
            message.delete()
            deleted_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'{deleted_count} message(s) éphémère(s) supprimé(s).'
            )
        )
