"""Stockage Cloudinary authentifie pour Brigi + Chat.

Tous les medias sont envoyes avec le delivery type ``authenticated``.
Les vues Django doivent verifier les droits avant d'appeler FileField.open().
Le fichier est ensuite rapatrie cote serveur via une URL signee ; cette URL
n'est pas envoyee au navigateur.
"""

import posixpath
import tempfile
import uuid
from pathlib import PurePosixPath
import requests

import cloudinary
import cloudinary.uploader
from cloudinary.utils import cloudinary_url

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, SuspiciousFileOperation
from django.core.files import File
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible


IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff",
}

# Cloudinary classe aussi les fichiers audio dans resource_type="video".
VIDEO_EXTENSIONS = {
    ".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v", ".mpeg", ".mpg",
    ".3gp", ".ogv", ".mp3", ".wav", ".ogg", ".m4a", ".aac",
}


@deconstructible
class AuthenticatedCloudinaryStorage(Storage):
    """Stockage distant Cloudinary avec livraison authentifiee."""

    delivery_type = "authenticated"
    download_timeout = 90
    spool_max_size = 8 * 1024 * 1024  # Au-dela de 8 Mo, fichier temporaire sur disque.

    def _configure_cloudinary(self):
        """Configure le SDK depuis les variables d'environnement Django."""
        cloud_name = getattr(settings, "CLOUDINARY_CLOUD_NAME", "")
        api_key = getattr(settings, "CLOUDINARY_API_KEY", "")
        api_secret = getattr(settings, "CLOUDINARY_API_SECRET", "")

        if not all((cloud_name, api_key, api_secret)):
            raise ImproperlyConfigured(
                "Configuration Cloudinary incomplete. Definis CLOUDINARY_CLOUD_NAME, "
                "CLOUDINARY_API_KEY et CLOUDINARY_API_SECRET dans l'environnement."
            )

        cloudinary.config(
            cloud_name=cloud_name,
            api_key=api_key,
            api_secret=api_secret,
            secure=True,
        )

    @staticmethod
    def _asset_details(name):
        """Retourne (public_id, resource_type, extension) depuis le nom Django."""
        normalized = str(name).replace("\\", "/").lstrip("/")
        path = PurePosixPath(normalized)
        extension = path.suffix.lower()

        if extension in IMAGE_EXTENSIONS:
            resource_type = "image"
            public_id = path.with_suffix("").as_posix()
        elif extension in VIDEO_EXTENSIONS:
            resource_type = "video"
            public_id = path.with_suffix("").as_posix()
        else:
            # Pour les fichiers raw, l'extension fait partie du public_id.
            resource_type = "raw"
            public_id = path.as_posix()

        return public_id, resource_type, extension

    def get_available_name(self, name, max_length=None):
        """Ajoute un suffixe aleatoire sans requete de verification distante."""
        normalized = str(name).replace("\\", "/")
        directory, filename = posixpath.split(normalized)
        root, extension = posixpath.splitext(filename)
        token = uuid.uuid4().hex

        directory_prefix = f"{directory}/" if directory else ""
        if max_length is not None:
            available_root_length = (
                max_length - len(directory_prefix) - len(extension) - len(token) - 1
            )
            if available_root_length < 1:
                raise SuspiciousFileOperation(
                    "Le nom du fichier est trop long pour le stockage Cloudinary."
                )
            root = root[:available_root_length]

        unique_filename = f"{root}_{token}{extension}"
        return posixpath.join(directory, unique_filename) if directory else unique_filename

    def _save(self, name, content):
        """Envoie le fichier a Cloudinary et conserve un nom avec extension en base."""
        self._configure_cloudinary()
        public_id, resource_type, _ = self._asset_details(name)

        try:
            if hasattr(content, "seek"):
                content.seek(0)

            cloudinary.uploader.upload(
                content,
                public_id=public_id,
                resource_type=resource_type,
                type=self.delivery_type,
                overwrite=False,
                unique_filename=False,
                use_filename=False,
            )
        except Exception as exc:
            # Ne pas laisser une erreur Cloudinary passer silencieusement.
            raise OSError(f"Echec de l'envoi du media vers Cloudinary : {exc}") from exc

        # Django stocke ce nom dans le champ ImageField/FileField.
        # L'extension est conservee pour les controles MIME des vues existantes.
        return name

    def url(self, name):
        """Construit une URL signee ; ne pas l'exposer directement aux templates."""
        self._configure_cloudinary()
        public_id, resource_type, extension = self._asset_details(name)

        options = {
            "resource_type": resource_type,
            "type": self.delivery_type,
            "sign_url": True,
            "secure": True,
        }
        if resource_type != "raw" and extension:
            options["format"] = extension.lstrip(".")

        signed_url, _ = cloudinary_url(public_id, **options)
        return signed_url

    def _open(self, name, mode="rb"):
        """Telecharge l'asset signe depuis Cloudinary dans un fichier temporaire."""
        if mode not in ("rb", "r"):
            raise ValueError("Le stockage Cloudinary n'accepte que la lecture des medias.")

        temp_file = tempfile.SpooledTemporaryFile(
            max_size=self.spool_max_size,
            mode="w+b",
        )

        response = None

        try:
            response = requests.get(
                self.url(name),
                stream=True,
                timeout=(10, self.download_timeout),
                verify=True,
            )

            if response.status_code == 404:
                raise FileNotFoundError(name)

            response.raise_for_status()

            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    temp_file.write(chunk)

            temp_file.seek(0)
            return File(temp_file, name=name)

        except FileNotFoundError:
            temp_file.close()
            raise

        except requests.HTTPError as exc:
            temp_file.close()
            status = exc.response.status_code if exc.response is not None else "inconnu"
            raise OSError(
                f"Cloudinary a retourne HTTP {status} lors de la lecture."
            ) from exc

        except requests.RequestException as exc:
            temp_file.close()
            raise OSError(
                f"Impossible de lire le media sur Cloudinary : {exc}"
            ) from exc

        except Exception:
            temp_file.close()
            raise

        finally:
            if response is not None:
                response.close()


    def _head(self, name):
        """Retourne les entetes HTTP du media, ou None si le media est absent."""
        response = None

        try:
            response = requests.head(
                self.url(name),
                timeout=30,
                verify=True,
                allow_redirects=True,
            )

            if response.status_code == 404:
                return None

            response.raise_for_status()
            return response.headers.copy()

        except requests.RequestException as exc:
            status = (
                exc.response.status_code
                if exc.response is not None
                else None
            )

            if status is not None:
                raise OSError(
                    f"Cloudinary a retourne HTTP {status}."
                ) from exc

            raise OSError(
                f"Verification Cloudinary impossible : {exc}"
            ) from exc

        finally:
            if response is not None:
                response.close()

    def exists(self, name):
        return self._head(name) is not None

    def size(self, name):
        headers = self._head(name)
        if headers is None:
            raise FileNotFoundError(name)
        content_length = headers.get("Content-Length")
        if content_length is None:
            raise NotImplementedError("Cloudinary n'a pas fourni la taille du media.")
        return int(content_length)

        def delete(self, name):
            """Supprime un média Cloudinary et signale tout échec."""
            self._configure_cloudinary()
            public_id, resource_type, _ = self._asset_details(name)

            result = cloudinary.uploader.destroy(
                public_id,
                resource_type=resource_type,
                type=self.delivery_type,
                invalidate=True,
            )

            # Un fichier déjà absent ne nécessite aucune suppression.
            if result.get("result") not in {"ok", "not found"}:
                raise OSError(
                    f"Echec de la suppression Cloudinary : {result}"
                )

            return True
