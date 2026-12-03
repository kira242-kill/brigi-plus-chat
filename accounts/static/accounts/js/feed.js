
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
// ==========================================================

document.addEventListener('DOMContentLoaded', () => {

    const articles = document.querySelectorAll('[data-feed-article]');

    if (!articles.length) return;

    // ------------------------------------------------------
    // RÉCUPÉRATION DU TOKEN CSRF
    // ------------------------------------------------------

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

    // ------------------------------------------------------
    // ENVOI DES ÉVÉNEMENTS AU SERVEUR
    // ------------------------------------------------------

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
                throw new Error(
                    `Erreur HTTP ${response.status}`
                );
            }

            return response.json();
        })
        .catch(error => {
            console.error(
                `Erreur de suivi (${eventType}) :`,
                error
            );

            return null;
        });
    }

    // ------------------------------------------------------
    // ÉTAT DE VISIBILITÉ DES PUBLICATIONS
    // ------------------------------------------------------

    const articleStates = new Map();

    const articleObserver = new IntersectionObserver(entries => {

        entries.forEach(entry => {
            const article = entry.target;
            const id = article.dataset.articleId;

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

                // Une impression par publication pendant cette page.
                if (!state.impressionSent) {
                    sendEvent(article, 'impression');
                    state.impressionSent = true;
                }

                // Le compteur ne tourne que lorsque la publication
                // est réellement visible et que l'onglet est actif.
                if (!state.interval) {
                    state.interval = setInterval(() => {

                        if (
                            !state.visible ||
                            document.visibilityState !== 'visible'
                        ) {
                            return;
                        }

                        state.visibleSeconds++;

                        if (
                            state.visibleSeconds >= 3 &&
                            !state.viewSent
                        ) {
                            sendEvent(article, 'view');
                            state.viewSent = true;
                        }

                    }, 1000);
                }

            } else if (!visible && state.visible) {
                state.visible = false;

                if (state.interval) {
                    clearInterval(state.interval);
                    state.interval = null;
                }
            }
        });

    }, {
        threshold: [0, 0.5, 0.75]
    });

    articles.forEach(article => {
        articleObserver.observe(article);
    });

    // ------------------------------------------------------
    // GESTION DE LA VISIBILITÉ DES VIDÉOS
    // ------------------------------------------------------

    let activeVideo = null;

    const videoStates = new Map();

    const videoObserver = new IntersectionObserver(entries => {

        entries.forEach(entry => {
            const video = entry.target;

            const state = videoStates.get(video);

            if (!state) return;

            const visible =
                entry.isIntersecting &&
                entry.intersectionRatio >= 0.5;

            state.visible = visible;

            if (visible) {

                // Une seule vidéo automatique à la fois.
                if (activeVideo && activeVideo !== video) {
                    const previousState = videoStates.get(activeVideo);

                    if (previousState) {
                        previousState.autoPaused = true;
                    }

                    activeVideo.pause();
                }

                activeVideo = video;

                // Respecte une pause manuelle de l'utilisateur.
                if (
                    !state.userPaused &&
                    video.paused &&
                    document.visibilityState === 'visible'
                ) {
                    video.play().catch(() => {
                        // Lecture automatique refusée par le navigateur.
                    });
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

    // ------------------------------------------------------
    // SUIVI DU TEMPS VIDÉO RÉELLEMENT REGARDÉ
    // ------------------------------------------------------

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

    document.querySelectorAll('[data-feed-video]').forEach(video => {

        const state = {
            visible: false,
            userPaused: false,
            autoPaused: false,
            watchedSeconds: 0,
            lastPosition: null
        };

        videoStates.set(video, state);

        videoObserver.observe(video);

        // L'utilisateur reprend volontairement la lecture.
        video.addEventListener('play', () => {
            state.userPaused = false;
            state.autoPaused = false;
        });

        // Une pause volontaire doit être respectée.
        video.addEventListener('pause', () => {

            if (!state.autoPaused) {
                state.userPaused = true;
            }

            flushVideoWatch(video, state);
        });

        // On mesure l'avancement réel de la vidéo.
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

        // Une recherche dans la vidéo ne doit pas être comptée.
        video.addEventListener('seeking', () => {
            state.lastPosition = null;
        });

        video.addEventListener('seeked', () => {
            state.lastPosition = video.currentTime;
        });

        // Dernier segment à la fin de la vidéo.
        video.addEventListener('ended', () => {
            flushVideoWatch(video, state);
            state.lastPosition = null;
        });

        // Quand la vidéo est interrompue par une erreur.
        video.addEventListener('error', () => {
            flushVideoWatch(video, state);
        });
    });

    // ------------------------------------------------------
    // QUAND L'UTILISATEUR CHANGE D'ONGLET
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

            // Arrête les compteurs de visibilité.
            articleStates.forEach(state => {
                if (state.interval) {
                    clearInterval(state.interval);
                    state.interval = null;
                }
            });

        } else {

            // Reprend uniquement le suivi des publications visibles.
            articleStates.forEach((state, id) => {

                if (state.visible && !state.interval) {

                    const article = document.querySelector(
                        `[data-article-id="${id}"][data-feed-article]`
                    );

                    if (!article) return;

                    state.interval = setInterval(() => {

                        if (
                            state.visible &&
                            document.visibilityState === 'visible'
                        ) {
                            state.visibleSeconds++;

                            if (
                                state.visibleSeconds >= 3 &&
                                !state.viewSent
                            ) {
                                sendEvent(article, 'view');
                                state.viewSent = true;
                            }
                        }

                    }, 1000);
                }
            });
        }
    });

    // ------------------------------------------------------
    // NETTOYAGE LORSQUE L'UTILISATEUR QUITTE LA PAGE
    // ------------------------------------------------------

    window.addEventListener('pagehide', () => {

        articleStates.forEach(state => {
            if (state.interval) {
                clearInterval(state.interval);
            }
        });

        videoStates.forEach((state, video) => {
            flushVideoWatch(video, state);
        });
    });
});
