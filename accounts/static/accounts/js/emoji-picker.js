
document.addEventListener('DOMContentLoaded', () => {
    // Émojis disponibles dans le sélecteur.
    const emojiGroups = {
        "Visages": [
            "😀", "😃", "😄", "😁", "😆", "😅", "😂", "🤣",
            "😊", "😇", "🙂", "😉", "😍", "🥰", "😘", "😎",
            "🤔", "😢", "😭", "😡", "🥳", "🤗", "😴", "🙄"
        ],
        "Gestes": [
            "👋", "👌", "👍", "👎", "👏", "🙌", "🤝", "🙏",
            "💪", "✌️", "🤞", "🫶", "❤️", "💔", "💕", "💯"
        ],
        "Nature": [
            "🐶", "🐱", "🐼", "🦁", "🐸", "🦋", "🌹", "🌻",
            "🌞", "🌈", "🔥", "⭐", "🌍", "🍀", "🌙", "☀️"
        ],
        "Objets": [
            "🎉", "🎁", "🎂", "🏆", "⚽", "🎮", "📱", "💻",
            "📷", "🎵", "🎧", "🚀", "💡", "💎", "💰", "📚"
        ],
        "Nourriture": [
            "🍕", "🍔", "🍟", "🌭", "🍗", "🍰", "🍫", "🍎",
            "🍓", "🍉", "🍇", "☕", "🥤", "🍿", "🍩", "🍪"
        ]
    };

    // Initialise un sélecteur dans chaque formulaire de conversation.
    document.querySelectorAll('.chat-compose-form').forEach((form) => {
        const textarea = form.querySelector('.chat-input');

        if (!textarea || form.querySelector('.emoji-picker-toggle')) {
            return;
        }

        form.classList.add('emoji-picker-form');

        // Bouton d'ouverture du sélecteur.
        const toggle = document.createElement('button');
        toggle.type = 'button';
        toggle.className = 'emoji-picker-toggle';
        toggle.textContent = '😊';
        toggle.setAttribute('aria-label', 'Choisir un émoji');
        toggle.setAttribute('aria-expanded', 'false');

        // Panneau du sélecteur.
        const panel = document.createElement('div');
        panel.className = 'emoji-picker-panel';
        panel.hidden = true;

        const heading = document.createElement('div');
        heading.className = 'emoji-picker-heading';
        heading.textContent = 'Choisis un émoji';
        panel.appendChild(heading);

        // Création des catégories.
        Object.entries(emojiGroups).forEach(([category, emojis]) => {
            const section = document.createElement('section');
            section.className = 'emoji-picker-category';

            const title = document.createElement('div');
            title.className = 'emoji-picker-category-title';
            title.textContent = category;
            section.appendChild(title);

            const grid = document.createElement('div');
            grid.className = 'emoji-picker-grid';

            emojis.forEach((emoji) => {
                const button = document.createElement('button');
                button.type = 'button';
                button.className = 'emoji-picker-item';
                button.textContent = emoji;
                button.setAttribute('aria-label', emoji);

                button.addEventListener('click', () => {
                    const start = textarea.selectionStart;
                    const end = textarea.selectionEnd;
                    const value = textarea.value;

                    textarea.value =
                        value.slice(0, start) +
                        emoji +
                        value.slice(end);

                    const cursor = start + emoji.length;
                    textarea.focus();
                    textarea.setSelectionRange(cursor, cursor);

                    // Déclenche notamment le redimensionnement automatique.
                    textarea.dispatchEvent(new Event('input', {
                        bubbles: true
                    }));

                    panel.hidden = true;
                    toggle.setAttribute('aria-expanded', 'false');
                });

                grid.appendChild(button);
            });

            section.appendChild(grid);
            panel.appendChild(section);
        });

        // Insère le bouton à côté de la zone de saisie.
        textarea.before(toggle);
        form.appendChild(panel);

        toggle.addEventListener('click', () => {
            const willOpen = panel.hidden;

            document.querySelectorAll('.emoji-picker-panel').forEach((other) => {
                other.hidden = true;
            });

            document.querySelectorAll('.emoji-picker-toggle').forEach((other) => {
                other.setAttribute('aria-expanded', 'false');
            });

            panel.hidden = !willOpen;
            toggle.setAttribute('aria-expanded', String(willOpen));
        });
    });

    // Ferme les sélecteurs en cliquant en dehors.
    document.addEventListener('click', (event) => {
        if (event.target.closest('.emoji-picker-form')) {
            return;
        }

        document.querySelectorAll('.emoji-picker-panel').forEach((panel) => {
            panel.hidden = true;
        });

        document.querySelectorAll('.emoji-picker-toggle').forEach((button) => {
            button.setAttribute('aria-expanded', 'false');
        });
    });

    // Ferme les sélecteurs avec la touche Échap.
    document.addEventListener('keydown', (event) => {
        if (event.key !== 'Escape') {
            return;
        }

        document.querySelectorAll('.emoji-picker-panel').forEach((panel) => {
            panel.hidden = true;
        });

        document.querySelectorAll('.emoji-picker-toggle').forEach((button) => {
            button.setAttribute('aria-expanded', 'false');
        });
    });
});
