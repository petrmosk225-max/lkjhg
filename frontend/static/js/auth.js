/* auth.js */

document.addEventListener('DOMContentLoaded', () => {
    // Если уже авторизован — на дашборд
    if (localStorage.getItem('ov_token')) {
        window.location.href = '/dashboard';
        return;
    }

    const tabs = document.querySelectorAll('.auth-tabs .tab');
    const loginForm = document.getElementById('login-form');
    const regForm = document.getElementById('register-form');

    // Переключение вкладок
    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            tabs.forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            const which = tab.dataset.tab;
            loginForm.style.display = which === 'login' ? 'block' : 'none';
            regForm.style.display = which === 'register' ? 'block' : 'none';
            document.getElementById('login-error').textContent = '';
            document.getElementById('reg-error').textContent = '';
        });
    });

    // Вход
    loginForm.addEventListener('submit', async(e) => {
        e.preventDefault();
        const errEl = document.getElementById('login-error');
        const btn = document.getElementById('login-btn');
        errEl.textContent = '';
        errEl.classList.remove('visible');
        btn.disabled = true;
        btn.textContent = 'Входим...';
        try {
            const data = await API.auth.login(
                document.getElementById('login-email').value.trim(),
                document.getElementById('login-password').value
            );
            setToken(data.access_token);
            window.location.href = '/dashboard';
        } catch (err) {
            errEl.textContent = err.message;
            errEl.classList.add('visible');
            btn.disabled = false;
            btn.textContent = 'Войти';
        }
    });

    // Регистрация
    regForm.addEventListener('submit', async(e) => {
        e.preventDefault();
        const errEl = document.getElementById('reg-error');
        const btn = document.getElementById('reg-btn');
        const pass = document.getElementById('reg-password').value;
        const pass2 = document.getElementById('reg-password2').value;
        errEl.textContent = '';
        errEl.classList.remove('visible');

        if (pass !== pass2) {
            errEl.textContent = 'Пароли не совпадают';
            errEl.classList.add('visible');
            return;
        }
        if (pass.length < 8) {
            errEl.textContent = 'Пароль должен быть не менее 8 символов';
            errEl.classList.add('visible');
            return;
        }

        btn.disabled = true;
        btn.textContent = 'Создаём аккаунт...';
        try {
            const data = await API.auth.register(
                document.getElementById('reg-email').value.trim(),
                pass
            );
            setToken(data.access_token);
            window.location.href = '/dashboard';
        } catch (err) {
            errEl.textContent = err.message;
            errEl.classList.add('visible');
            btn.disabled = false;
            btn.textContent = 'Создать аккаунт';
        }
    });
});