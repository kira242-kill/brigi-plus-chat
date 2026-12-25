
document.addEventListener('DOMContentLoaded', () => {
    // Détecte les caractères emoji.
    const emojiPattern = /[\p{Extended_Pictographic}\p{Regional_Indicator}]/u;
    const keycapPattern = /^[0-9#*]\uFE0F?\u20E3$/u;

    // Découpe correctement les emojis, y compris ceux composés.
    function getCharacters(text) {
        if (typeof Intl.Segmenter === 'function') {
            const segmenter = new Intl.Segmenter(
                undefined,
                { granularity: 'grapheme' }
            );

            return Array.from(
                segmenter.segment(text),
                item => item.segment
            );
        }

        return Array.from(text);
    }

    // Analyse un message et applique sa taille.
    function formatMessageEmojis(element) {
        if (element.dataset.emojiSizeChecked === 'true') {
            return;
        }

        const text = element.textContent.trim();

        if (!text) return;

        const characters = getCharacters(text);

        // Vérifie que chaque caractère visible est un emoji.
        const emojisOnly = characters.every(character =>
            /\s/u.test(character) ||
            emojiPattern.test(character) ||
            keycapPattern.test(character)
        );

        if (!emojisOnly) return;

        const emojis = characters.filter(character =>
            !/\s/u.test(character)
        );

        if (emojis.length >= 1 && emojis.length <= 3) {
            element.classList.add('message-emoji-large');
        } else if (emojis.length >= 4 && emojis.length <= 6) {
            element.classList.add('message-emoji-medium');
        }

        element.dataset.emojiSizeChecked = 'true';
    }

    // Traite les messages déjà affichés.
    function scanMessages() {
        document.querySelectorAll('[data-message-content]').forEach(
            formatMessageEmojis
        );
    }

    scanMessages();

    // Traite également les nouveaux messages reçus par AJAX.
    const observer = new MutationObserver(scanMessages);

    observer.observe(document.body, {
        childList: true,
        subtree: true
    });
});
