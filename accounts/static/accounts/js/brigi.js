
    // Agrandit les zones de texte au fur et à mesure de la saisie.
    document.querySelectorAll('[data-autogrow]').forEach((field) => {
        const resize = () => {
            field.style.height = 'auto';
            field.style.height = `${Math.min(field.scrollHeight, 420)}px`;
        };
        field.addEventListener('input', resize);
        resize();
    });

    // Ouvre ou ferme les petits menus de pièces jointes.
    document.querySelectorAll('[data-menu-toggle]').forEach((button) => {
        button.addEventListener('click', () => {
            const menuId = button.getAttribute('aria-controls');
            const menu = document.getElementById(menuId);
            if (!menu) return;
            const willOpen = menu.hidden;
            document.querySelectorAll('.attachment-menu').forEach((otherMenu) => {
                otherMenu.hidden = true;
            });
            document.querySelectorAll('[data-menu-toggle]').forEach((otherButton) => {
                otherButton.setAttribute('aria-expanded', 'false');
            });
            menu.hidden = !willOpen;
            button.setAttribute('aria-expanded', String(willOpen));
        });
    });

    // Déclenche le bon sélecteur de fichier sans afficher le champ natif.
    document.querySelectorAll('[data-file-picker]').forEach((button) => {
        button.addEventListener('click', () => {
            const input = document.getElementById(button.dataset.filePicker);
            if (!input) return;
            if (button.dataset.accept) input.accept = button.dataset.accept;
            input.click();
            const menu = button.closest('.attachment-menu');
            if (menu) menu.hidden = true;
            const toggle = menu && document.querySelector(`[aria-controls="${menu.id}"]`);
            if (toggle) toggle.setAttribute('aria-expanded', 'false');
        });
    });

    // Affiche le nom du fichier choisi et empêche une sélection concurrente image/vidéo.
    document.querySelectorAll('[data-file-input]').forEach((input) => {
        input.addEventListener('change', () => {
            const form = input.closest('form');
            const label = form && form.querySelector('[data-file-name]')
                ? form.querySelector('[data-file-name]')
                : document.querySelector('[data-file-name]');
            if (input.files && input.files.length) {
                if (input.name === 'image' || input.name === 'video') {
                    const otherName = input.name === 'image' ? 'video' : 'image';
                    const other = form && form.querySelector(`input[name="${otherName}"]`);
                    if (other) other.value = '';
                }
                if (label) {
                    if (input.name === 'image' && input.files.length > 1) {
                        label.textContent = `${input.files.length} images sélectionnées`;
                    } else {
                        label.textContent = `Fichier sélectionné : ${input.files[0].name}`;
                    }
                    label.hidden = false;
                }
            } else if (label) {
                label.textContent = '';
                label.hidden = true;
            }
        });
    });

    // Ferme les menus lorsque l'utilisateur clique ailleurs.
    document.addEventListener('click', (event) => {
        if (event.target.closest('.attachment-menu-wrap')) return;
        document.querySelectorAll('.attachment-menu').forEach((menu) => { menu.hidden = true; });
        document.querySelectorAll('[data-menu-toggle]').forEach((button) => {
            button.setAttribute('aria-expanded', 'false');
        });
    });

    // Place la conversation sur les messages les plus récents.
    document.querySelectorAll('[data-chat-history]').forEach((history) => {
        history.scrollTop = history.scrollHeight;
    });

    // ==========================================================
    // COMMENTAIRES, RÉPONSES ET J'AIME — AJAX
    // Fonctionne dans la page détail et dans la fenêtre modale.
    // ==========================================================

    document.addEventListener('submit', async (event) => {
        const form = event.target.closest('.comment-ajax-form');
        if (!form) return;

        event.preventDefault();

        if (form.dataset.submitting === 'true') return;

        const submitButton = form.querySelector('button[type="submit"]');

        // Détermine la liste correspondant au formulaire utilisé.
        const modal = form.closest('#comments-modal');
        const container = modal || document;
        const list = container.querySelector('[data-comment-list]');

        if (!list) {
            console.error('Liste des commentaires introuvable.');
            return;
        }

        form.dataset.submitting = 'true';
        if (submitButton) submitButton.disabled = true;

        const oldScrollY = window.scrollY;

        try {
            const response = await fetch(form.action, {
                method: 'POST',
                body: new FormData(form),
                headers: {
                    'X-Requested-With': 'XMLHttpRequest'
                },
                credentials: 'same-origin'
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || 'La requête a échoué.');
            }

            list.innerHTML = data.html;

            // Met à jour le compteur dans le bon espace.
            const count = container.querySelector(
                modal ? '[data-modal-comment-count]' : '.comment-count'
            );

            if (count) count.textContent = data.count;

            // Vide uniquement le champ du formulaire principal.
            if (form.classList.contains('comment-composer')) {
                const textarea = form.querySelector('textarea');

                if (textarea) {
                    textarea.value = '';
                    textarea.style.height = 'auto';
                }
            }

            // Ouvre les réponses parentes pour rendre visible le commentaire.
            if (data.focus_comment_id) {
                const target = list.querySelector(
                    `#comment-${data.focus_comment_id}`
                );

                if (target) {
                    let parent = target.parentElement;

                    while (parent) {
                        if (parent.tagName === 'DETAILS') {
                            parent.open = true;
                        }
                        parent = parent.parentElement;
                    }

                    target.scrollIntoView({
                        block: 'nearest',
                        behavior: 'smooth'
                    });
                } else if (!modal) {
                    window.scrollTo({
                        top: oldScrollY,
                        behavior: 'instant'
                    });
                }
            }

        } catch (error) {
            window.alert(error.message);

        } finally {
            form.dataset.submitting = 'false';
            if (submitButton) submitButton.disabled = false;
        }
    });


// Menu latéral compact pour les écrans mobiles.
document.addEventListener('DOMContentLoaded', () => {
    const toggle = document.querySelector('[data-mobile-menu-toggle]');
    const menu = document.getElementById('mobile-site-menu');
    if (!toggle || !menu) return;

    const closeMenu = () => {
        menu.classList.remove('is-open');
        toggle.classList.remove('is-active');
        toggle.setAttribute('aria-expanded', 'false');
        toggle.setAttribute('aria-label', 'Ouvrir le menu de navigation');
    };

    toggle.addEventListener('click', () => {
        const opening = !menu.classList.contains('is-open');
        menu.classList.toggle('is-open', opening);
        toggle.classList.toggle('is-active', opening);
        toggle.setAttribute('aria-expanded', String(opening));
        toggle.setAttribute('aria-label', opening ? 'Fermer le menu de navigation' : 'Ouvrir le menu de navigation');
    });

    menu.querySelectorAll('a').forEach((link) => link.addEventListener('click', closeMenu));
    document.addEventListener('click', (event) => {
        if (!menu.contains(event.target) && !toggle.contains(event.target)) closeMenu();
    });
    document.addEventListener('keydown', (event) => {
        if (event.key === 'Escape') closeMenu();
    });
    window.addEventListener('resize', () => {
        if (window.innerWidth > 760) closeMenu();
    });
});

// Ferme les menus lorsque l'historique défile.
document.addEventListener('scroll', (event) => {
    if (!event.target.closest?.('[data-chat-history]')) {
        return;
    }

    document.querySelectorAll(
        '.private-chat-shell .message-actions[open]'
    ).forEach((menu) => {
        menu.open = false;
    });
}, true);

// ==========================================================
// THÈMES SANS RECHARGER LA PAGE
// Le contenu en cours de rédaction reste dans les champs.
// ==========================================================
async function brigiSubmitThemeForm(form) {
    const submitButton = form.querySelector('button[type="submit"]');
    const selector = form.querySelector('[data-theme-palette-select]');
    if (submitButton) submitButton.disabled = true;

    try {
        const response = await fetch(form.action, {
            method: 'POST',
            body: new FormData(form),
            headers: { 'X-Requested-With': 'XMLHttpRequest' },
            credentials: 'same-origin'
        });
        const data = await response.json();
        if (!response.ok || !data.ok) {
            throw new Error(data.error || 'Impossible d’enregistrer le thème.');
        }

        // Modification des attributs CSS à chaud, sans navigation ni perte du brouillon.
        document.documentElement.dataset.theme = data.theme;
        document.documentElement.dataset.mode = data.mode;

        const modeForm = document.querySelector('[data-theme-ajax="mode"]');
        if (modeForm) {
            const modeInput = modeForm.querySelector('input[name="mode"]');
            const modeButton = modeForm.querySelector('button[type="submit"]');
            if (modeInput) modeInput.value = data.mode === 'light' ? 'dark' : 'light';
            if (modeButton) {
                const nextMode = data.mode === 'light' ? 'sombre' : 'clair';
                const icon = modeButton.querySelector('.theme-mode-icon');

                if (icon) {
                    icon.textContent = data.mode === 'light' ? '☾' : '☀';
                }

                modeButton.title = `Passer au mode ${nextMode}`;
                modeButton.setAttribute(
                    'aria-label',
                    `Passer au mode ${nextMode}`
                );
            }
        }

        if (selector) selector.value = data.theme;
    } catch (error) {
        // On restaure le choix visuel du sélecteur si le serveur refuse la demande.
        if (selector) selector.value = document.documentElement.dataset.theme || 'glacier';
        let notice = form.querySelector('[data-theme-feedback]');
        if (!notice) {
            notice = document.createElement('small');
            notice.dataset.themeFeedback = 'true';
            notice.className = 'theme-feedback';
            form.appendChild(notice);
        }
        notice.textContent = error.message;
    } finally {
        if (submitButton) submitButton.disabled = false;
    }
}

document.addEventListener('submit', (event) => {
    const form = event.target.closest('[data-theme-ajax]');
    if (!form) return;
    event.preventDefault();
    brigiSubmitThemeForm(form);
});

document.addEventListener('change', (event) => {
    const selector = event.target.closest('[data-theme-palette-select]');
    if (!selector) return;
    const form = selector.closest('form[data-theme-ajax="palette"]');
    if (form) brigiSubmitThemeForm(form);
});

// ==========================================================
// ENREGISTRER LES RÉGLAGES ÉPHÉMÈRES SANS RECHARGEMENT
// ==========================================================
document.addEventListener('submit', async (event) => {
    const form = event.target.closest('[data-chat-settings-form]');
    if (!form) return;
    event.preventDefault();
    const button = form.querySelector('button[type="submit"]');
    const feedback = form.querySelector('[data-settings-feedback]');
    if (button) button.disabled = true;

    try {
        const response = await fetch(form.action, {
            method: 'POST',
            body: new FormData(form),
            headers: { 'X-Requested-With': 'XMLHttpRequest' },
            credentials: 'same-origin'
        });
        const data = await response.json();
        if (!response.ok || !data.ok) {
            throw new Error(data.error || 'Impossible d’enregistrer les réglages.');
        }
        if (feedback) feedback.textContent = data.enabled
            ? 'Messages éphémères activés pour les prochains envois.'
            : 'Messages éphémères désactivés pour les prochains envois.';

        // Met à jour la présence du sélecteur de durée au prochain envoi
        // sans recharger la page : la page ne perd donc aucun texte saisi.
        const composer = document.querySelector('.chat-compose-form');
        const durationPicker = composer && composer.querySelector('.message-duration-picker');
        if (durationPicker) durationPicker.hidden = !data.enabled;
    } catch (error) {
        if (feedback) feedback.textContent = error.message;
    } finally {
        if (button) button.disabled = false;
    }
});

// Retire de l'écran les messages dont le délai est arrivé à échéance.
function brigiHideExpiredMessages() {
    const now = Date.now();
    document.querySelectorAll('[data-message-expires-at]').forEach((message) => {
        const expiry = Date.parse(message.dataset.messageExpiresAt);
        if (Number.isFinite(expiry) && expiry <= now) {
            message.classList.add('is-expired');
            window.setTimeout(() => message.remove(), 220);
        }
    });
}

document.addEventListener('DOMContentLoaded', () => {
    brigiHideExpiredMessages();
    window.setInterval(brigiHideExpiredMessages, 1000);
});


// ==========================================================
// ACTIONS DE MESSAGES SANS RECHARGER LA CONVERSATION
// ==========================================================
document.addEventListener('submit', async (event) => {
    const form = event.target.closest('[data-message-action], [data-conversation-action]');
    if (!form) return;
    event.preventDefault();
    const action = form.dataset.messageAction || form.dataset.conversationAction;
    if (action === 'clear' && !window.confirm('Effacer cette discussion uniquement de ton historique ? Les autres participants conserveront leurs messages.')) return;
    const button = form.querySelector('button[type="submit"]');
    if (button) button.disabled = true;
    try {
        const response = await fetch(form.action, {
            method: 'POST', body: new FormData(form),
            headers: { 'X-Requested-With': 'XMLHttpRequest' },
            credentials: 'same-origin'
        });
        const data = await response.json();
        if (!response.ok || !data.ok) throw new Error(data.error || data.message || 'Action impossible.');
        if (action === 'hide') {
            const article = form.closest('[data-chat-message]');
            if (article) article.remove();
        } else if (action === 'edit') {
            const article = form.closest('[data-chat-message]');
            const content = article && article.querySelector('[data-message-content]');
            if (content) content.textContent = data.content;
            else if (article) {
                const paragraph = article.querySelector('p');
                if (paragraph) paragraph.textContent = data.content;
            }
            if (article && !article.querySelector('[data-edited-label]')) {
                const label = document.createElement('small');
                label.className = 'message-edited-label'; label.dataset.editedLabel = 'true';
                label.textContent = 'Modifié'; article.appendChild(label);
            }
            const details = form.closest('details'); if (details) details.open = false;
        } else if (action === 'clear') {
            document.querySelectorAll('[data-chat-message]').forEach((item) => item.remove());
            const history = document.querySelector('[data-chat-history]');
            if (history) {
                const empty = document.createElement('div'); empty.className = 'empty-state chat-empty';
                empty.textContent = 'Discussion effacée de ton historique. Les autres participants conservent leurs messages.';
                history.appendChild(empty);
            }
        }
    } catch (error) {
        window.alert(error.message);
    } finally {
        if (button) button.disabled = false;
    }
});

// ==========================================================
// POSITIONNEMENT INTELLIGENT DES MENUS D'ACTIONS DES MESSAGES
// ==========================================================

document.addEventListener('toggle', (event) => {
    const details = event.target;

    // Ne concerne que les menus des messages privés.
    if (
        !details.matches ||
        !details.matches('.private-chat-shell .message-actions')
    ) {
        return;
    }

    // Si le menu vient de se fermer, rien à repositionner.
    if (!details.open) return;

    // Ferme les autres menus éventuellement ouverts.
    document.querySelectorAll(
        '.private-chat-shell .message-actions[open]'
    ).forEach((otherMenu) => {
        if (otherMenu !== details) {
            otherMenu.open = false;
        }
    });

    const summary = details.querySelector('summary');
    const menu = details.querySelector('.message-actions-menu');

    if (!summary || !menu) return;

    // Attend que le navigateur affiche le menu avant de mesurer.
    window.requestAnimationFrame(() => {
        if (!details.open) return;

        const buttonRect = summary.getBoundingClientRect();

        // Force un positionnement indépendant de l'historique.
        menu.style.position = 'fixed';
        menu.style.left = '0px';
        menu.style.top = '0px';
        menu.style.right = 'auto';
        menu.style.bottom = 'auto';
        menu.style.visibility = 'hidden';

        const menuRect = menu.getBoundingClientRect();

        const margin = 8;
        const viewportWidth = window.innerWidth;
        const viewportHeight = window.innerHeight;

        // Empêche le menu de dépasser horizontalement.
        const left = Math.max(
            margin,
            Math.min(
                buttonRect.right - menuRect.width,
                viewportWidth - menuRect.width - margin
            )
        );

        // Choisit le côté vertical offrant le plus de place.
        const spaceBelow = viewportHeight - buttonRect.bottom - margin;
        const spaceAbove = buttonRect.top - margin;

        const openBelow =
            menuRect.height <= spaceBelow ||
            spaceBelow >= spaceAbove;

        const availableSpace = openBelow
            ? spaceBelow
            : spaceAbove;

        const maxHeight = Math.max(
            1,
            Math.min(360, availableSpace)
        );

        menu.style.maxHeight = `${maxHeight}px`;
        menu.style.overflowY = 'auto';

        // Mesure à nouveau après la limitation de hauteur.
        const finalHeight = menu.getBoundingClientRect().height;

        const top = openBelow
            ? buttonRect.bottom
            : buttonRect.top - finalHeight;

        menu.style.left = `${left}px`;
        menu.style.top = `${Math.max(
            margin,
            Math.min(top, viewportHeight - finalHeight - margin)
        )}px`;

        menu.style.visibility = 'visible';
    });
}, true);

// Ferme le menu ouvert lorsque la fenêtre change de dimensions.
window.addEventListener('resize', () => {
    document.querySelectorAll(
        '.private-chat-shell .message-actions[open]'
    ).forEach((menu) => {
        menu.open = false;
    });
});

// Onglets Messages / Médias / Documents dans un groupe.
document.addEventListener('click', (event) => {
    const button = event.target.closest('[data-group-tab]');
    if (!button) return;
    const shell = button.closest('.group-chat-shell');
    if (!shell) return;
    const selected = button.dataset.groupTab;
    shell.querySelectorAll('[data-group-tab]').forEach((item) => {
        const active = item === button;
        item.classList.toggle('is-active', active);
        item.setAttribute('aria-selected', String(active));
    });
    shell.querySelectorAll('[data-group-panel]').forEach((panel) => {
        panel.hidden = panel.dataset.groupPanel !== selected;
    });
});


// ==========================================================
// J'AIME AJAX — ACCUEIL BRIGI + CHAT
// Mise à jour sans rechargement de la page.
// ==========================================================


document.addEventListener('submit', async (event) => {

    // Récupère uniquement les formulaires de J'aime.
    const form = event.target.closest('.like-ajax-form');

    if (!form) return;

    event.preventDefault();

    // Évite les doubles clics pendant la requête.
    if (form.dataset.submitting === 'true') return;

    const button = form.querySelector('[data-like-button]');
    const label = button?.querySelector('[data-like-label]');
    const articleCard = form.closest('.article-card');

    if (!button || !articleCard) return;

    form.dataset.submitting = 'true';
    button.disabled = true;

    try {

        // Envoie la demande au serveur Django.
        const response = await fetch(form.action, {
            method: 'POST',
            body: new FormData(form),
            headers: {
                'X-Requested-With': 'XMLHttpRequest'
            },
            credentials: 'same-origin'
        });

        const data = await response.json();

        if (!response.ok || !data.ok) {
            throw new Error(
                data.error || "Impossible de modifier le J'aime."
            );
        }

        // Met à jour l'apparence du bouton.
        button.classList.toggle('is-liked', data.liked);

        button.setAttribute(
            'aria-pressed',
            String(data.liked)
        );

        // Met à jour le texte du bouton.
        if (label) {
            label.textContent = data.liked ? 'Aimé' : "J'aime";
        }

        // Détecte si la publication est une vidéo verticale.
        const isVideo = Boolean(
            form.closest('.article-card-video')
        );

        // Actualise tous les compteurs de cette publication.
        articleCard.querySelectorAll('[data-like-count]').forEach(
            (countElement) => {

                if (isVideo) {

                    // Vidéo : nombre uniquement.
                    countElement.textContent = data.total_likes;

                } else {

                    // Publication classique : compteur complet.
                    countElement.textContent =
                        `👍 ${data.total_likes} J'aime`;

                }
            }
        );

        // Affiche ou masque le cœur des publications populaires.
        const heart = articleCard.querySelector('[data-popular-heart]');

        if (heart) {
            heart.hidden = data.total_likes < 10;
        }

    } catch (error) {

        console.error('Erreur J’aime AJAX :', error);

        window.alert(error.message);

    } finally {

        form.dataset.submitting = 'false';
        button.disabled = false;

    }

});


// ==========================================================
// GALERIE DES PUBLICATIONS — AGRANDISSEMENT DES IMAGES
// ==========================================================

document.addEventListener('click', (event) => {
    const closeButton = event.target.closest('[data-lightbox-close]');
    const dialog = document.getElementById('brigi-image-lightbox');

    if (closeButton && dialog) {
        dialog.close();
        return;
    }

    const trigger = event.target.closest('[data-lightbox-src]');
    if (!trigger || !dialog) return;

    const image = dialog.querySelector('[data-lightbox-image]');
    if (!image) return;

    event.preventDefault();
    image.src = trigger.dataset.lightboxSrc;
    image.alt = trigger.dataset.lightboxAlt || 'Image agrandie';

    if (typeof dialog.showModal === 'function') {
        dialog.showModal();
    } else {
        window.open(image.src, '_blank', 'noopener');
    }
});

const brigiImageLightbox = document.getElementById('brigi-image-lightbox');
if (brigiImageLightbox) {
    brigiImageLightbox.addEventListener('click', (event) => {
        if (event.target === brigiImageLightbox) {
            brigiImageLightbox.close();
        }
    });
}



// ==========================================================
// PARTAGE NATIF DES PUBLICATIONS
// ==========================================================

document.addEventListener("submit", async function (event) {

    const form = event.target.closest(".share-ajax-form");

    if (!form) return;

    event.preventDefault();

    const button = form.querySelector('button[type="submit"]');

    if (button && button.disabled) return;

    if (button) button.disabled = true;

    try {

        // Construit le lien public de la publication.
        const shareUrl = new URL(
            form.dataset.shareUrl || window.location.href,
            window.location.origin
        ).href;

        const shareData = {
            title: form.dataset.shareTitle || "Brigi + Chat",
            text: "Découvre cette publication sur Brigi + Chat.",
            url: shareUrl
        };

        // Ouvre le menu natif de partage si le navigateur le permet.
        if (navigator.share) {

            try {

                // Important : appeler le partage avant toute attente réseau.
                await navigator.share(shareData);

            } catch (shareError) {

                // L'utilisateur a simplement fermé le menu.
                if (shareError.name === "AbortError") {
                    return;
                }

                throw shareError;
            }

        } else if (navigator.clipboard && navigator.clipboard.writeText) {

            // Solution de remplacement : copie le lien.
            await navigator.clipboard.writeText(shareUrl);

            alert("Lien de la publication copié !");

        } else {

            // Dernier recours pour les navigateurs anciens.
            window.prompt("Copiez le lien de cette publication :", shareUrl);
        }

        // Enregistre le partage sur Brigi + Chat.
        const response = await fetch(form.action, {
            method: "POST",
            body: new FormData(form),
            headers: {
                "X-Requested-With": "XMLHttpRequest"
            },
            credentials: "same-origin"
        });

        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(data.message || "Partage impossible.");
        }

        // Actualise le compteur.
        const counter = form.querySelector("[data-share-count]");

        if (counter) {
            counter.textContent = data.total_shares;
        }

        // Indique que la publication a été partagée.
        if (button) {
            button.title = data.message;
            button.classList.add("is-shared");
        }

    } catch (error) {

        console.error("Erreur de partage :", error);

        alert("Impossible de partager cette publication.");

    } finally {

        if (button) button.disabled = false;

    }

});



// ==========================================================
// RÉCEPTION AUTOMATIQUE DES MESSAGES PRIVÉS — AJAX
// Interroge le serveur toutes les 4 secondes sans recharger
// la page et actualise les accusés de lecture.
// ==========================================================

document.addEventListener('DOMContentLoaded', () => {
    const history = document.querySelector(
        '[data-chat-history][data-poll-url]'
    );

    // Cette fonctionnalité concerne uniquement les conversations privées.
    if (!history) {
        return;
    }

    const pollUrl = history.dataset.pollUrl;
    let pollingInProgress = false;

    async function pollPrivateMessages() {
        if (pollingInProgress || document.hidden) {
            return;
        }

        pollingInProgress = true;

        try {
            // Récupère le dernier message selon la date et son UUID.
            const existingMessages = Array.from(
                history.querySelectorAll('[data-chat-message]')
            );

            let lastCursor = null;

            existingMessages.forEach((message) => {
                const date = message.dataset.messageCreatedAt || '';
                const id = (
                    message.dataset.messageId || ''
                ).toLowerCase();

                if (!date || !id) return;

                if (
                    !lastCursor ||
                    date > lastCursor.date ||
                    (
                        date === lastCursor.date &&
                        id > lastCursor.id
                    )
                ) {
                    lastCursor = {date, id};
                }
            });

            // Transmet les deux éléments du curseur au serveur.
            const url = new URL(pollUrl, window.location.origin);

            if (lastCursor) {
                url.searchParams.set('after', lastCursor.date);
                url.searchParams.set('after_id', lastCursor.id);
            }

            const response = await fetch(url, {
                method: 'GET',
                credentials: 'same-origin',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest'
                }
            });

            if (!response.ok) {
                return;
            }

            const data = await response.json();

            if (!data.ok) {
                return;
            }

            // Vérifie si l'utilisateur consulte déjà le bas de la conversation.
            const distanceFromBottom =
                history.scrollHeight -
                history.scrollTop -
                history.clientHeight;

            const shouldScroll =
                distanceFromBottom < 150;

            // Supprime le message d'accueil si de nouveaux messages arrivent.
            if (data.messages_html && data.messages_html.trim()) {
                history.querySelector('.chat-empty')?.remove();

                // Insère uniquement les messages qui ne sont pas déjà présents.
                const temporaryContainer = document.createElement('div');
                temporaryContainer.innerHTML = data.messages_html;

                temporaryContainer.querySelectorAll(
                    '[data-chat-message]'
                ).forEach((message) => {
                    const messageId = message.dataset.messageId;

                    if (
                        messageId &&
                        !history.querySelector(
                            `[data-message-id="${messageId}"]`
                        )
                    ) {
                        const row = message.closest('.chat-message-row');

                        if (row) {
                            history.appendChild(row);
                        }
                    }
                });

                // Respecte le mécanisme d'expiration déjà existant.
                if (typeof brigiHideExpiredMessages === 'function') {
                    brigiHideExpiredMessages();
                }

                // Descend uniquement si l'utilisateur était déjà en bas.
                if (shouldScroll) {
                    history.scrollTop = history.scrollHeight;
                }
            }

            // Actualise les accusés de lecture des messages envoyés.
            if (Array.isArray(data.receipts)) {
                data.receipts.forEach((receiptData) => {
                    const message = history.querySelector(
                        `[data-message-id="${receiptData.message_id}"]`
                    );

                    if (!message) {
                        return;
                    }

                    const receiptContainer = message.querySelector(
                        '.read-receipts'
                    );

                    if (!receiptContainer) {
                        return;
                    }

                    receiptContainer.replaceChildren();

                    if (
                        Array.isArray(receiptData.readers) &&
                        receiptData.readers.length > 0
                    ) {
                        receiptData.readers.forEach((reader) => {
                            const line = document.createElement('small');
                            line.textContent =
                                `Lu par ${reader.username} · ${reader.read_at}`;

                            receiptContainer.appendChild(line);
                        });
                    } else {
                        const line = document.createElement('small');
                        line.textContent = 'Envoyé · pas encore lu';
                        receiptContainer.appendChild(line);
                    }
                });
            }

        } catch (error) {
            console.error(
                'Erreur de réception automatique des messages :',
                error
            );
        } finally {
            pollingInProgress = false;
        }
    }

    // Première vérification immédiate.
    pollPrivateMessages();

    // Vérification automatique toutes les 4 secondes.
    window.setInterval(pollPrivateMessages, 4000);
});


// ==========================================================
// RÉCEPTION AUTOMATIQUE DES MESSAGES DE GROUPE — AJAX
// Interroge le serveur toutes les 4 secondes.
// Actualise les messages et les accusés de lecture.
// ==========================================================

document.addEventListener('DOMContentLoaded', () => {

    const history = document.querySelector(
        '[data-chat-history][data-group-poll-url]'
    );

    // Cette fonctionnalité concerne uniquement les groupes.
    if (!history) {
        return;
    }

    const pollUrl = history.dataset.groupPollUrl;
    let pollingInProgress = false;

    async function pollGroupMessages() {

        if (pollingInProgress || document.hidden) {
            return;
        }

        pollingInProgress = true;

        try {

            // Recherche le dernier message selon la date et son UUID.
            const existingMessages = Array.from(
                history.querySelectorAll('[data-chat-message]')
            );

            let lastCursor = null;

            existingMessages.forEach((message) => {

                const date = message.dataset.messageCreatedAt || '';
                const id = (
                    message.dataset.messageId || ''
                ).toLowerCase();

                if (!date || !id) {
                    return;
                }

                if (
                    !lastCursor ||
                    date > lastCursor.date ||
                    (
                        date === lastCursor.date &&
                        id > lastCursor.id
                    )
                ) {
                    lastCursor = {date, id};
                }
            });

            // Prépare la requête AJAX.
            const url = new URL(pollUrl, window.location.origin);

            if (lastCursor) {
                url.searchParams.set('after', lastCursor.date);
                url.searchParams.set('after_id', lastCursor.id);
            }

            const response = await fetch(url, {
                method: 'GET',
                credentials: 'same-origin',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest'
                }
            });

            if (!response.ok) {
                return;
            }

            const data = await response.json();

            if (!data.ok) {
                return;
            }

            // Vérifie si l'utilisateur est déjà en bas de l'historique.
            const distanceFromBottom =
                history.scrollHeight -
                history.scrollTop -
                history.clientHeight;

            const shouldScroll = distanceFromBottom < 150;

            // Insère les nouveaux messages sans doublons.
            if (data.messages_html && data.messages_html.trim()) {

                history.querySelector('.chat-empty')?.remove();

                const temporaryContainer = document.createElement('div');
                temporaryContainer.innerHTML = data.messages_html;

                temporaryContainer.querySelectorAll(
                    '[data-chat-message]'
                ).forEach((message) => {

                    const messageId = message.dataset.messageId;

                    if (!messageId) {
                        return;
                    }

                    const alreadyExists = Array.from(
                        history.querySelectorAll('[data-message-id]')
                    ).some((existing) => (
                        existing.dataset.messageId === messageId
                    ));

                    if (alreadyExists) {
                        return;
                    }

                    const row = message.closest('.chat-message-row');

                    if (row) {
                        history.appendChild(row);
                    }
                });

                // Conserve le système d'expiration existant.
                if (typeof brigiHideExpiredMessages === 'function') {
                    brigiHideExpiredMessages();
                }

                // Descend uniquement si l'utilisateur était déjà en bas.
                if (shouldScroll) {
                    history.scrollTop = history.scrollHeight;
                }
            }

            // Actualise les accusés de lecture des messages envoyés.
            if (Array.isArray(data.receipts)) {

                data.receipts.forEach((receiptData) => {

                    const message = Array.from(
                        history.querySelectorAll('[data-message-id]')
                    ).find((item) => (
                        item.dataset.messageId === receiptData.message_id
                    ));

                    if (!message) {
                        return;
                    }

                    const receiptContainer = message.querySelector(
                        '[data-group-receipts]'
                    );

                    const receiptSummary = message.querySelector(
                        '.receipt-details summary'
                    );

                    if (!receiptContainer || !receiptSummary) {
                        return;
                    }

                    const readers = Array.isArray(receiptData.readers)
                        ? receiptData.readers
                        : [];

                    // Actualise le nombre de lectures.
                    receiptSummary.textContent =
                        `Lectures : ${readers.length}`;

                    // Reconstruit la liste des lecteurs.
                    receiptContainer.replaceChildren();

                    if (readers.length > 0) {

                        readers.forEach((reader) => {

                            const line = document.createElement('small');

                            line.textContent =
                                `${reader.username} · ${reader.read_at}`;

                            receiptContainer.appendChild(line);
                        });

                    } else {

                        const line = document.createElement('small');

                        line.textContent =
                            'Aucune lecture enregistrée.';

                        receiptContainer.appendChild(line);
                    }
                });
            }

        } catch (error) {

            console.error(
                'Erreur de réception automatique des messages de groupe :',
                error
            );

        } finally {

            pollingInProgress = false;
        }
    }

    // Première vérification immédiate.
    pollGroupMessages();

    // Vérification automatique toutes les 4 secondes.
    window.setInterval(pollGroupMessages, 4000);

});

// ==========================================================
// COMPTEUR AUTOMATIQUE DES MESSAGES NON LUS
// Actualisation toutes les 5 secondes.
// ==========================================================

document.addEventListener('DOMContentLoaded', () => {

    const messageLink = document.querySelector(
        '[data-message-unread-url]'
    );

    const badge = document.querySelector(
        '[data-message-unread-badge]'
    );

    // Arrêter si la navigation Messages n'existe pas.
    if (!messageLink || !badge) {
        return;
    }

    const counterUrl = messageLink.dataset.messageUnreadUrl;

    // Récupération du compteur depuis le serveur.
    async function updateUnreadMessagesCount() {
        try {
            const response = await fetch(counterUrl, {
                method: 'GET',
                credentials: 'same-origin',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest'
                }
            });

            if (!response.ok) {
                return;
            }

            const data = await response.json();
            const count = Number(data.unread_count);

            if (!Number.isFinite(count) || count < 0) {
                return;
            }

            // Afficher ou masquer le badge.
            if (count > 0) {
                badge.textContent = count > 99 ? '99+' : String(count);
                badge.style.display = 'block';
            } else {
                badge.textContent = '';
                badge.style.display = 'none';
            }

            // Mettre à jour l'accessibilité.
            messageLink.setAttribute(
                'aria-label',
                count > 0
                    ? `Messages, ${count} non lus`
                    : 'Messages'
            );

        } catch (error) {
            console.error(
                'Erreur du compteur des messages :',
                error
            );
        }
    }

    // Première actualisation.
    updateUnreadMessagesCount();

    // Actualisation automatique toutes les 5 secondes.
    window.setInterval(updateUnreadMessagesCount, 5000);

});