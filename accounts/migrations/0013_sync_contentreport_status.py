from django.db import migrations


def synchronize_report_status(apps, schema_editor):
    ContentReport = apps.get_model('accounts', 'ContentReport')

    # Conserve le statut traité des anciens signalements.
    ContentReport.objects.filter(
        is_resolved=True
    ).update(status='resolved')


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0012_contentreport_moderation_note_contentreport_status'),
    ]

    operations = [
        migrations.RunPython(
            synchronize_report_status,
            migrations.RunPython.noop
        ),
    ]