
from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import Article, Comment, Profile
from django.contrib.auth import get_user_model

User = get_user_model()

# FORMULAIRE D'INSCRIPTION
class RegisterForm(UserCreationForm):

    email = forms.EmailField(
        required=True,
        label="Adresse e-mail"
    )

    class Meta:
        model = User
        fields = ['username', 'email', 'password1', 'password2']

    def clean_email(self):
        email = self.cleaned_data.get('email')

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "Cette adresse e-mail est déjà utilisée."
            )

        return email


# FORMULAIRE DE PUBLICATION D'ARTICLE
class ArticleForm(forms.ModelForm):

    class Meta:
        model = Article
        fields = ['title', 'content', 'image', 'is_published']

        labels = {
            'title': 'Titre de l’article',
            'content': 'Contenu',
            'image': 'Image de couverture',
            'is_published': 'Publier immédiatement',
        }

        widgets = {
            'content': forms.Textarea(attrs={
                'rows': 8,
                'placeholder': 'Rédigez votre article...'
            })
        }


# FORMULAIRE DE COMMENTAIRE
class CommentForm(forms.ModelForm):

    class Meta:
        model = Comment
        fields = ['content']

        labels = {
            'content': 'Votre commentaire'
        }

        widgets = {
            'content': forms.Textarea(attrs={
                'rows': 3,
                'placeholder': 'Écrivez votre commentaire...'
            })
        }


# FORMULAIRE DE MODIFICATION DU PROFIL
class ProfileForm(forms.ModelForm):

    class Meta:
        model = Profile
        fields = ['photo', 'bio', 'is_public']

        labels = {
            'photo': 'Photo de profil',
            'bio': 'Biographie',
            'is_public': 'Rendre mon profil public'
        }
