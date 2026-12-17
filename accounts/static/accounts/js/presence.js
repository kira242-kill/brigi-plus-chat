
document.addEventListener('DOMContentLoaded', () => {
    const widgets = document.querySelectorAll('.presence-widget');

    if (!widgets.length) return;

    // Récupère le jeton CSRF depuis la page ou le cookie Django.
    function getCsrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        if (meta) return meta.content;

        const cookie = document.cookie
            .split('; ')
            .find(row => row.startsWith('csrftoken='));

        return cookie ? decodeURIComponent(cookie.split('=')[1]) : '';
    }

    // Affiche la dernière connexion ou le statut en ligne.
    async function updatePresence(widget) {
        const url = widget.dataset.presenceUrl;
        const label = widget.hasAttribute('data-presence-label')
            ? widget
            : widget.querySelector('[data-presence-label]');

        if (!url || !label) return;

        try {
            const response = await fetch(url, {
                method: 'GET',
                credentials: 'same-origin',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest'
                }
            });

            if (!response.ok) throw new Error('Erreur de présence');

            const data = await response.json();

            if (data.online) {
                label.textContent = '● En ligne';
                label.classList.add('is-online');
                label.classList.remove('is-offline');
            } else {
                label.classList.remove('is-online');
                label.classList.add('is-offline');

                if (data.last_seen) {
                    const date = new Date(data.last_seen);
                    label.textContent = 'Dernière connexion : ' +
                        new Intl.DateTimeFormat('fr-FR', {
                            dateStyle: 'short',
                            timeStyle: 'short'
                        }).format(date);
                } else {
                    label.textContent = 'Dernière connexion inconnue';
                }
            }
        } catch (error) {
            label.textContent = 'Statut indisponible';
        }
    }

    // Interroge le statut sans renouveler l'activité.
    widgets.forEach(updatePresence);

    setInterval(() => {
        if (document.visibilityState === 'visible') {
            widgets.forEach(updatePresence);
        }
    }, 30000);

    // Enregistre une activité réelle, au maximum toutes les 30 secondes.
    let lastActivityPing = 0;

    async function sendActivity() {
        const now = Date.now();

        if (now - lastActivityPing < 30000) return;

        const url = widgets[0].dataset.activityUrl;
        if (!url) return;

        lastActivityPing = now;

        try {
            await fetch(url, {
                method: 'POST',
                credentials: 'same-origin',
                headers: {
                    'X-CSRFToken': getCsrfToken(),
                    'X-Requested-With': 'XMLHttpRequest'
                }
            });
        } catch (error) {
            console.error('Impossible d’actualiser la présence.');
        }
    }

    ['pointerdown', 'keydown', 'touchstart'].forEach(eventName => {
        document.addEventListener(eventName, sendActivity, {
            passive: true
        });
    });
});
