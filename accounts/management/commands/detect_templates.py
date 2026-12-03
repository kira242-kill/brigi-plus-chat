
from pathlib import Path
import ast

from django.conf import settings
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Vérifie les templates présents et ceux appelés dans views.py"

    def handle(self, *args, **options):

        app_dir = Path(settings.BASE_DIR) / "accounts"
        views_file = app_dir / "views.py"

        template_dirs = [
            app_dir / "templates",
            Path(settings.BASE_DIR) / "templates",
        ]

        self.stdout.write("\n========== DÉTECTION DES TEMPLATES ==========\n")

        # 1. Recherche des fichiers HTML présents.
        existing_templates = set()

        for directory in template_dirs:
            if directory.exists():
                for file in directory.rglob("*.html"):
                    relative_name = file.relative_to(directory).as_posix()
                    existing_templates.add(relative_name)

        self.stdout.write("TEMPLATES TROUVÉS :")

        for name in sorted(existing_templates):
            self.stdout.write(f"  [OK] {name}")

        # 2. Lecture de views.py.
        if not views_file.exists():
            self.stdout.write(self.style.ERROR(
                "\nERREUR : accounts/views.py introuvable."
            ))
            return

        source = views_file.read_text(encoding="utf-8")
        tree = ast.parse(source)

        called_templates = set()

        # 3. Détection des appels render().
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue

            function_name = None

            if isinstance(node.func, ast.Name):
                function_name = node.func.id

            elif isinstance(node.func, ast.Attribute):
                function_name = node.func.attr

            if function_name != "render":
                continue

            if len(node.args) >= 2:
                template_arg = node.args[1]

                if isinstance(template_arg, ast.Constant):
                    if isinstance(template_arg.value, str):
                        called_templates.add(template_arg.value)

        # 4. Comparaison.
        self.stdout.write("\nTEMPLATES APPELÉS DANS views.py :")

        for name in sorted(called_templates):
            if name in existing_templates:
                self.stdout.write(self.style.SUCCESS(
                    f"  [OK] {name}"
                ))
            else:
                self.stdout.write(self.style.ERROR(
                    f"  [INTROUVABLE] {name}"
                ))

        # 5. Templates présents mais non appelés directement.
        unused = existing_templates - called_templates

        self.stdout.write("\nTEMPLATES NON APPELÉS DIRECTEMENT DANS views.py :")

        if unused:
            for name in sorted(unused):
                self.stdout.write(f"  [INFO] {name}")
        else:
            self.stdout.write("  Aucun.")

        self.stdout.write("\n========== FIN DE LA DÉTECTION ==========\n")
