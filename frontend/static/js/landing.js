/* landing.js */

document.addEventListener('DOMContentLoaded', () => {
    // Если уже авторизован — сразу на дашборд
    if (localStorage.getItem('ov_token')) {
        window.location.href = '/dashboard';
        return;
    }

    // Форма раннего доступа
    const betaForm = document.getElementById('beta-form');
    if (betaForm) {
        betaForm.addEventListener('submit', (e) => {
            e.preventDefault();
            const email = document.getElementById('beta-email').value.trim();
            if (email) {
                showToast('Заявка принята! Мы свяжемся с вами.');
                betaForm.reset();
            }
        });
    }
});