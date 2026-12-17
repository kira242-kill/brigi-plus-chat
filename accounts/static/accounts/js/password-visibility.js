
document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('input[type="password"]').forEach((input) => {
        if (input.dataset.visibilityReady === 'true') return;

        input.dataset.visibilityReady = 'true';

        // Créer le conteneur du champ.
        const wrapper = document.createElement('div');
        wrapper.className = 'password-field-wrapper';

        input.parentNode.insertBefore(wrapper, input);
        wrapper.appendChild(input);

        // Créer le bouton de visibilité.
        const toggle = document.createElement('button');
        toggle.type = 'button';
        toggle.className = 'password-visibility-toggle';
        toggle.textContent = '👁';
        toggle.setAttribute('aria-label', 'Afficher le mot de passe');
        toggle.setAttribute('aria-pressed', 'false');
        toggle.title = 'Afficher le mot de passe';

        wrapper.appendChild(toggle);

        toggle.addEventListener('click', () => {
            const isHidden = input.type === 'password';

            input.type = isHidden ? 'text' : 'password';
            toggle.textContent = isHidden ? '🙈' : '👁';
            toggle.setAttribute(
                'aria-label',
                isHidden ? 'Masquer le mot de passe' : 'Afficher le mot de passe'
            );
            toggle.setAttribute('aria-pressed', String(isHidden));
            toggle.title = isHidden ? 'Masquer le mot de passe' : 'Afficher le mot de passe';

            input.focus();
        });
    });
});
