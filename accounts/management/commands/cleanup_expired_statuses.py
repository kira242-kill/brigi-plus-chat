from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import Status


class Command(BaseCommand):
    help = "Supprime les statuts expirés et leurs fichiers associés."

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help="Affiche le nombre de statuts expirés sans rien supprimer."
        )

    def handle(self, *args, **options):
        expired_statuses = Status.objects.filter(
            expires_at__lte=timezone.now()
        ).order_by('expires_at')

        if options['dry_run']:
            count = expired_statuses.count()
            self.stdout.write(
                self.style.WARNING(
                    f"Simulation : {count} statut(s) expiré(s) seraient supprimés. "
                    "Aucun fichier ni enregistrement n'a été modifié."
                )
            )
            return

        deleted_count = 0
        failed_count = 0

        for status in expired_statuses.iterator(chunk_size=200):
            try:
                # Si le fichier ne peut pas être supprimé, on garde
                # l'enregistrement afin de pouvoir retenter au prochain passage.
                if status.media:
                    status.media.delete(save=False)

                status.delete()
                deleted_count += 1

            except Exception as error:
                failed_count += 1
                self.stderr.write(
                    self.style.ERROR(
                        f"Statut {status.pk} conservé : échec du nettoyage ({error})."
                    )
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Nettoyage terminé : {deleted_count} statut(s) supprimé(s), "
                f"{failed_count} échec(s)."
            )
        )
