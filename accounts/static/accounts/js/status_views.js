/* ==========================================================
   STORIES : DÉTECTION DES CONSULTATIONS À L'ÉCRAN
   ========================================================== */

document.addEventListener('DOMContentLoaded', () => {

    const statusCards = document.querySelectorAll(
        '[data-status-view-url]'
    );

    const csrfToken = document.querySelector(
        'meta[name="csrf-token"]'
    )?.content;

    if (!statusCards.length || !csrfToken) {
        return;
    }

    // Enregistre une consultation quand au moins 60 %
    // de la carte apparaît dans la zone visible.
    const observer = new IntersectionObserver(async (entries) => {

        for (const entry of entries) {

            if (!entry.isIntersecting || entry.intersectionRatio < 0.6) {
                continue;
            }

            const card = entry.target;

            if (
                card.dataset.viewSending === 'true' ||
                card.dataset.viewed === 'true'
            ) {
                continue;
            }

            card.dataset.viewSending = 'true';

            try {

                const response = await fetch(
                    card.dataset.statusViewUrl,
                    {
                        method: 'POST',
                        headers: {
                            'X-CSRFToken': csrfToken,
                            'X-Requested-With': 'XMLHttpRequest'
                        },
                        credentials: 'same-origin'
                    }
                );

                const data = await response.json();

                if (!response.ok || !data.ok) {
                    throw new Error('Consultation non enregistrée.');
                }

                card.dataset.viewed = 'true';
                observer.unobserve(card);

            } catch (error) {

                console.error(
                    'Erreur de suivi de story :',
                    error
                );

            } finally {

                delete card.dataset.viewSending;

            }
        }

    }, {
        threshold: 0.6
    });

    statusCards.forEach(card => observer.observe(card));

});