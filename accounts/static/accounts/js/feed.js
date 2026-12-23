
// ==========================================================
// FENÊTRE DES COMMENTAIRES
// ==========================================================

document.addEventListener('DOMContentLoaded', () => {
    const modal = document.getElementById('comments-modal');

    if (!modal) return;

    const list = modal.querySelector('[data-comment-list]');
    const form = modal.querySelector('[data-modal-comment-form]');
    const count = modal.querySelector('[data-modal-comment-count]');
    const title = modal.querySelector('#comments-modal-title');

    let previousFocus = null;

    const closeModal = () => {
        modal.hidden = true;
        modal.setAttribute('aria-hidden', 'true');
        document.body.classList.remove('comments-modal-open');

        if (previousFocus) previousFocus.focus();
    };

    const openModal = async (button) => {
        previousFocus = button;

        modal.hidden = false;
        modal.setAttribute('aria-hidden', 'false');
        document.body.classList.add('comments-modal-open');

        title.textContent = 'Commentaires';
        list.textContent = 'Chargement des commentaires…';

        if (count) count.textContent = '…';

        if (form) {
            form.action = button.dataset.commentSubmitUrl;
            form.reset();
        }

        try {
            const response = await fetch(button.dataset.commentsUrl, {
                headers: {
                    'X-Requested-With': 'XMLHttpRequest'
                },
                credentials: 'same-origin'
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.error || 'Chargement impossible.'
                );
            }

            list.innerHTML = data.html;

            if (count) {
                count.textContent = data.count;
            }

            const textarea = form?.querySelector('textarea');

            if (textarea) textarea.focus();

        } catch (error) {
            list.textContent = error.message;
        }
    };

    document.addEventListener('click', (event) => {
        const openButton = event.target.closest('[data-comments-open]');

        if (openButton) {
            openModal(openButton);
            return;
        }

        if (event.target.closest('[data-comments-close]')) {
            closeModal();
        }
    });

    document.addEventListener('keydown', (event) => {
        if (event.key === 'Escape' && !modal.hidden) {
            closeModal();
        }
    });
});


// ==========================================================
// FIL PERSONNALISÉ : SUIVI DES PUBLICATIONS ET DES VIDÉOS
// Compatible avec la navigation AJAX.
// ==========================================================

(() => {
    let articleObserver = null;
    let videoObserver = null;
    let activeVideo = null;

    const articleStates = new Map();
    const videoStates = new Map();

    let currentArticles = [];
    let currentVideos = [];

    function getCookie(name) {
        const cookies = document.cookie.split(';');

        for (const cookie of cookies) {
            const item = cookie.trim();

            if (item.startsWith(name + '=')) {
                return decodeURIComponent(
                    item.substring(name.length + 1)
                );
            }
        }

        return null;
    }

    const csrfToken =
        document.querySelector('meta[name="csrf-token"]')?.content
        || getCookie('csrftoken');

    function sendEvent(article, eventType, extra = {}) {
        const url = article.dataset.trackUrl;

        if (!url || !csrfToken) {
            return Promise.resolve(null);
        }

        const body = new URLSearchParams({
            event_type: eventType,
            ...extra
        });

        return fetch(url, {
            method: 'POST',
            headers: {
                'X-CSRFToken': csrfToken,
                'X-Requested-With': 'XMLHttpRequest',
                'Content-Type': 'application/x-www-form-urlencoded'
            },
            body,
            credentials: 'same-origin'
        })
        .then(response => {
            if (!response.ok) {
                throw new Error(`Erreur HTTP ${response.status}`);
            }
            return response.json();
        })
        .catch(error => {
            console.error(`Erreur de suivi (${eventType}) :`, error);
            return null;
        });
    }

    function stopArticleTimer(state) {
        if (state.interval) {
            clearInterval(state.interval);
            state.interval = null;
        }
    }

    function startArticleTimer(article, state) {
        if (state.interval || !state.visible) return;

        state.interval = setInterval(() => {
            if (
                !state.visible ||
                document.visibilityState !== 'visible'
            ) {
                return;
            }

            state.visibleSeconds++;

            if (state.visibleSeconds >= 3 && !state.viewSent) {
                sendEvent(article, 'view');
                state.viewSent = true;
            }
        }, 1000);
    }

    function flushVideoWatch(video, state) {
        const seconds = Math.floor(state.watchedSeconds);

        if (seconds <= 0) return;

        const article = video.closest('[data-feed-article]');

        if (!article) return;

        sendEvent(article, 'video_watch', {
            watch_seconds: seconds,
            watch_position_seconds: Math.floor(video.currentTime)
        });

        state.watchedSeconds -= seconds;
    }

    function cleanupTracking() {
        if (articleObserver) {
            articleObserver.disconnect();
            articleObserver = null;
        }

        if (videoObserver) {
            videoObserver.disconnect();
            videoObserver = null;
        }

        articleStates.forEach(state => {
            stopArticleTimer(state);
            state.visible = false;
        });

        videoStates.forEach((state, video) => {
            flushVideoWatch(video, state);

            if (!video.paused) {
                state.autoPaused = true;
                video.pause();
            }
        });

        // Libère les références aux anciennes vidéos après leur suivi.
        videoStates.clear();
        articleStates.clear();

        activeVideo = null;
        currentArticles = [];
        currentVideos = [];
    }

    function initializeFeedTracking() {
        cleanupTracking();

        currentArticles = Array.from(
            document.querySelectorAll(
                '#feed-content [data-feed-article]'
            )
        );

        currentVideos = Array.from(
            document.querySelectorAll(
                '#feed-content [data-feed-video]'
            )
        );

        if (!currentArticles.length && !currentVideos.length) return;

        // --------------------------------------------------
        // OBSERVATION DES PUBLICATIONS
        // --------------------------------------------------
        if (currentArticles.length) {
            articleObserver = new IntersectionObserver(entries => {
                entries.forEach(entry => {
                    const article = entry.target;
                    const id = article.dataset.articleId;

                    if (!id) return;

                    const visible =
                        entry.isIntersecting &&
                        entry.intersectionRatio >= 0.5;

                    let state = articleStates.get(id);

                    if (!state) {
                        state = {
                            visible: false,
                            visibleSeconds: 0,
                            impressionSent: false,
                            viewSent: false,
                            interval: null
                        };

                        articleStates.set(id, state);
                    }

                    if (visible && !state.visible) {
                        state.visible = true;

                        if (!state.impressionSent) {
                            sendEvent(article, 'impression');
                            state.impressionSent = true;
                        }

                        if (document.visibilityState === 'visible') {
                            startArticleTimer(article, state);
                        }

                    } else if (!visible && state.visible) {
                        state.visible = false;
                        stopArticleTimer(state);
                    }
                });
            }, {
                threshold: [0, 0.5, 0.75]
            });



            currentArticles.forEach(article => {
                articleObserver.observe(article);
            });

        }

        // --------------------------------------------------
        // OBSERVATION DES VIDÉOS
        // --------------------------------------------------

        videoObserver = new IntersectionObserver(entries => {
            entries.forEach(entry => {
                const video = entry.target;
                const state = videoStates.get(video);

                if (!state) return;

                const visible =
                    entry.isIntersecting &&
                    entry.intersectionRatio >= 0.5;

                state.visible = visible;

                if (visible) {
                    if (activeVideo && activeVideo !== video) {
                        const previousState = videoStates.get(activeVideo);

                        if (previousState) {
                            previousState.autoPaused = true;
                        }

                        activeVideo.pause();
                    }

                    activeVideo = video;

                    if (
                        !state.userPaused &&
                        video.paused &&
                        document.visibilityState === 'visible'
                    ) {
                        video.play().catch(() => {});
                    }

                } else {
                    if (!video.paused) {
                        state.autoPaused = true;
                        video.pause();
                    }

                    if (activeVideo === video) {
                        activeVideo = null;
                    }
                }
            });
        }, {
            threshold: [0, 0.5, 0.75]
        });

        // --------------------------------------------------
        // COMPTAGE DU TEMPS VIDÉO
        // --------------------------------------------------

        currentVideos.forEach(video => {
            const state = {
                visible: false,
                userPaused: false,
                autoPaused: false,
                watchedSeconds: 0,
                lastPosition: null
            };

            videoStates.set(video, state);
            videoObserver.observe(video);

            video.addEventListener('play', () => {
                state.userPaused = false;
                state.autoPaused = false;
            });

            video.addEventListener('pause', () => {
                if (!state.autoPaused) {
                    state.userPaused = true;
                }

                flushVideoWatch(video, state);
            });

            video.addEventListener('timeupdate', () => {
                const currentPosition = video.currentTime;

                if (state.lastPosition === null) {
                    state.lastPosition = currentPosition;
                    return;
                }

                const difference =
                    currentPosition - state.lastPosition;

                state.lastPosition = currentPosition;

                if (
                    !video.paused &&
                    !video.ended &&
                    state.visible &&
                    document.visibilityState === 'visible' &&
                    difference > 0 &&
                    difference <= 1.5
                ) {
                    state.watchedSeconds += difference;

                    if (state.watchedSeconds >= 5) {
                        flushVideoWatch(video, state);
                    }
                }
            });

            video.addEventListener('seeking', () => {
                state.lastPosition = null;
            });

            video.addEventListener('seeked', () => {
                state.lastPosition = video.currentTime;
            });

            video.addEventListener('ended', () => {
                flushVideoWatch(video, state);
                state.lastPosition = null;
            });

            video.addEventListener('error', () => {
                flushVideoWatch(video, state);
            });
        });
    }

    // ------------------------------------------------------
    // CHANGEMENT DE VISIBILITÉ DE L'ONGLET DU NAVIGATEUR
    // ------------------------------------------------------

    document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'hidden') {
            if (activeVideo) {
                const state = videoStates.get(activeVideo);

                if (state) {
                    state.autoPaused = true;
                }

                activeVideo.pause();
                activeVideo = null;
            }

            articleStates.forEach(state => {
                stopArticleTimer(state);
            });

        } else {
            currentArticles.forEach(article => {
                const state = articleStates.get(
                    article.dataset.articleId
                );

                if (state && state.visible) {
                    startArticleTimer(article, state);
                }
            });
        }
    });

    // ------------------------------------------------------
    // NETTOYAGE AVANT DE QUITTER LA PAGE
    // ------------------------------------------------------

    window.addEventListener('pagehide', () => {
        articleStates.forEach(stopArticleTimer);

        videoStates.forEach((state, video) => {
            flushVideoWatch(video, state);
        });
    });

    // Première initialisation.
    document.addEventListener('DOMContentLoaded', () => {
        initializeFeedTracking();
    });

    // Réinitialisation après remplacement AJAX du fil.
    document.addEventListener('brigi:feed-updated', () => {
        initializeFeedTracking();
    });

    // Rend la fonction accessible à la navigation AJAX.
    window.brigiInitializeFeedTracking = initializeFeedTracking;
})();


// ==========================================================
// NAVIGATION AJAX : ONGLETS ET PAGINATION
// ==========================================================

document.addEventListener('click', async (event) => {
    const link = event.target.closest(
        '#feed-content a[data-feed-link]'
    );

    if (!link) return;

    // Respecte les ouvertures dans un nouvel onglet.
    if (
        event.ctrlKey ||
        event.metaKey ||
        event.shiftKey ||
        event.altKey ||
        event.button !== 0
    ) {
        return;
    }

    event.preventDefault();

    const container = document.getElementById('feed-content');

    if (!container) {
        window.location.href = link.href;
        return;
    }

    if (container.dataset.loading === 'true') return;

    container.dataset.loading = 'true';
    container.setAttribute('aria-busy', 'true');

    try {
        const response = await fetch(link.href, {
            headers: {
                'X-Requested-With': 'XMLHttpRequest'
            },
            credentials: 'same-origin'
        });

        const data = await response.json();

        if (!response.ok || !data.ok || !data.html) {
            throw new Error('Impossible de charger ce fil.');
        }

        container.innerHTML = data.html;

        // Met à jour l'adresse sans recharger la page.
        window.history.pushState({}, '', link.href);

        // Réinitialise le suivi des nouvelles publications.
        document.dispatchEvent(
            new Event('brigi:feed-updated')
        );

    } catch (error) {
        console.error(error);
        window.location.href = link.href;

    } finally {
        container.dataset.loading = 'false';
        container.removeAttribute('aria-busy');
    }
});


// ----------------------------------------------------------
// GESTION DES BOUTONS PRÉCÉDENT / SUIVANT DU NAVIGATEUR
// ----------------------------------------------------------

window.addEventListener('popstate', async () => {
    const container = document.getElementById('feed-content');

    if (!container) return;

    try {
        const response = await fetch(window.location.href, {
            headers: {
                'X-Requested-With': 'XMLHttpRequest'
            },
            credentials: 'same-origin'
        });

        const data = await response.json();

        if (!response.ok || !data.ok || !data.html) {
            window.location.reload();
            return;
        }

        container.innerHTML = data.html;

        document.dispatchEvent(
            new Event('brigi:feed-updated')
        );

    } catch (error) {
        console.error(error);
        window.location.reload();
    }
});


/* ==========================================================
   ABONNEMENT AJAX : SUIVRE / NE PLUS SUIVRE
   ========================================================== */

document.addEventListener('submit', async (event) => {
    const form = event.target.closest('[data-follow-ajax-form]');

    if (!form) {
        return;
    }

    event.preventDefault();

    // Éviter les doubles clics pendant la requête.
    if (form.dataset.submitting === 'true') {
        return;
    }

    const button = form.querySelector('button[type="submit"]');

    if (!button) {
        return;
    }

    const originalText = button.textContent.trim();

    form.dataset.submitting = 'true';
    button.disabled = true;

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

        if (!response.ok || !data.ok) {
            throw new Error(
                data.error || 'Impossible de modifier cet abonnement.'
            );
        }

        // Mettre à jour tous les boutons correspondant au même auteur.
        document.querySelectorAll('[data-follow-ajax-form]').forEach((otherForm) => {
            if (otherForm.action === form.action) {
                const otherButton = otherForm.querySelector(
                    'button[type="submit"]'
                );

                if (otherButton) {
                    otherButton.textContent = data.following
                        ? 'Ne plus suivre'
                        : '+ Suivre';
                }
            }
        });

        // Retour visuel à l'utilisateur.
        console.info(data.message);

    } catch (error) {
        console.error('Erreur abonnement AJAX :', error);

        alert(
            error.message || 'Une erreur est survenue. Réessaie.'
        );

        button.textContent = originalText;

    } finally {
        button.disabled = false;
        delete form.dataset.submitting;
    }
});
