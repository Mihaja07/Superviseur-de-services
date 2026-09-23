const settingsForm = document.getElementById('settings-form');
const settingsError = document.getElementById('settings-error');
const settingsSuccess = document.getElementById('settings-success');

settingsForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    settingsError.textContent = '';
    settingsSuccess.textContent = '';

    const email = document.getElementById('email-input').value.trim();
    const submitBtn = settingsForm.querySelector('button[type="submit"]');
    submitBtn.disabled = true;

    try {
        const res = await fetch('/api/settings', {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email }),
        });
        const body = await res.json();

        if (!res.ok) {
            settingsError.textContent = body.error || "Impossible d'enregistrer l'adresse email.";
            return;
        }

        settingsSuccess.textContent = 'Adresse email enregistrée.';
    } catch (err) {
        settingsError.textContent = 'Impossible de contacter le serveur.';
        console.error(err);
    } finally {
        submitBtn.disabled = false;
    }
});