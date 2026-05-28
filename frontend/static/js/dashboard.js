/* dashboard.js */

let currentUser = null;
let ratingChart = null;
let sentimentChart = null;
let allReviews = [];

document.addEventListener('DOMContentLoaded', async() => {
    const token = localStorage.getItem('ov_token');
    if (!token) { window.location.href = '/auth'; return; }

    try {
        currentUser = await API.auth.me();
    } catch (_) {
        window.location.href = '/auth';
        return;
    }

    initUI();
    await Promise.all([loadCompanies(), loadReviews(), loadAnalytics()]);
    renderSubscriptionPanel();
});

/* ─── UI инициализация ─── */
function initUI() {
    document.getElementById('user-email-display').textContent = currentUser.email;
    document.getElementById('pd-email').textContent = currentUser.email;
    document.getElementById('pd-plan').textContent =
        currentUser.role === 'premium' ? '👑 Premium' : 'Обычный план';

    // Профиль dropdown
    const trigger = document.getElementById('profile-trigger');
    const dropdown = document.getElementById('profile-dropdown');
    trigger.addEventListener('click', (e) => {
        e.stopPropagation();
        dropdown.classList.toggle('open');
    });
    document.addEventListener('click', () => dropdown.classList.remove('open'));

    document.getElementById('pd-logout').addEventListener('click', () => {
        localStorage.removeItem('ov_token');
        window.location.href = '/';
    });

    // Интеграции
    document.getElementById('add-integration-btn').addEventListener('click', () => {
        document.getElementById('add-integration-form').classList.toggle('open');
    });
    document.getElementById('int-cancel-btn').addEventListener('click', () => {
        document.getElementById('add-integration-form').classList.remove('open');
    });
    document.getElementById('int-submit-btn').addEventListener('click', addIntegration);

    // Фильтры
    ['filter-platform', 'filter-sort', 'filter-min-rating'].forEach(id => {
        document.getElementById(id).addEventListener('change', applyFilters);
    });

    // Отчёт
    const reportBtn = document.getElementById('gen-report-btn');
    if (reportBtn) reportBtn.addEventListener('click', generateReport);
}

/* ─── Компании / интеграции ─── */
async function loadCompanies() {
    try {
        const companies = await API.companies.list();
        renderConnectedGrid(companies);
    } catch (_) {}
}

function renderConnectedGrid(companies) {
    const grid = document.getElementById('connected-grid');
    if (!companies || companies.length === 0) {
        grid.innerHTML = '<div class="empty-state" style="padding:16px 0;font-size:0.85rem;">Нет подключённых платформ</div>';
        return;
    }
    const icons = { yandex: '🗺', '2gis': '📍', google: '🌐', ozon: '🛒' };
    grid.innerHTML = companies.map(c => `
        <div class="connected-item">
            <span class="ci-icon">${icons[c.platform] || '🔗'}</span>
            <span class="ci-name">${c.platform}</span>
            <button class="ci-remove" data-id="${c.id}" title="Удалить">✕</button>
        </div>
    `).join('');
    grid.querySelectorAll('.ci-remove').forEach(btn => {
        btn.addEventListener('click', async() => {
            try {
                await API.companies.remove(btn.dataset.id);
                showToast('Платформа удалена');
                await loadCompanies();
                await loadReviews();
            } catch (err) { showToast('Ошибка: ' + err.message); }
        });
    });
}

async function addIntegration() {
    const url = document.getElementById('int-url').value.trim();
    const platform = document.getElementById('int-platform').value;
    if (!url) { showToast('Введите ссылку'); return; }
    try {
        await API.companies.add(url, platform);
        showToast('Платформа подключена!');
        document.getElementById('int-url').value = '';
        document.getElementById('add-integration-form').classList.remove('open');
        await loadCompanies();
        await loadReviews();
    } catch (err) { showToast('Ошибка: ' + err.message); }
}

/* ─── Отзывы ─── */
async function loadReviews() {
    try {
        const data = await API.reviews.list();
        allReviews = Array.isArray(data) ? data : (data.reviews || []);
        applyFilters();
    } catch (_) {
        allReviews = [];
        renderReviews([]);
    }
}

function applyFilters() {
    const platform = document.getElementById('filter-platform').value;
    const sort = document.getElementById('filter-sort').value;
    const minRating = parseInt(document.getElementById('filter-min-rating').value) || 0;

    let filtered = allReviews.filter(r => {
        if (platform && r.platform !== platform) return false;
        if (minRating && r.rating < minRating) return false;
        return true;
    });

    if (sort === 'rating_desc') filtered.sort((a, b) => b.rating - a.rating);
    else if (sort === 'rating_asc') filtered.sort((a, b) => a.rating - b.rating);
    else filtered.sort((a, b) => new Date(b.created_at) - new Date(a.created_at));

    renderReviews(filtered);
}

function renderReviews(reviews) {
    const list = document.getElementById('reviews-list');
    const countEl = document.getElementById('reviews-count');
    countEl.textContent = reviews.length ? `${reviews.length} отзывов` : '';

    if (!reviews.length) {
        list.innerHTML = `<div class="empty-state"><div class="empty-icon">📭</div><div>Нет отзывов по выбранным фильтрам</div></div>`;
        return;
    }

    list.innerHTML = reviews.map(r => {
                const stars = '★'.repeat(r.rating) + '☆'.repeat(5 - r.rating);
                const date = r.created_at ? new Date(r.created_at).toLocaleDateString('ru-RU') : '';
                const platformIcons = { yandex: '🗺', '2gis': '📍', google: '🌐', ozon: '🛒' };
                const icon = platformIcons[r.platform] || '💬';
                const sentClass = r.sentiment === 'positive' ? 'sent-pos' : r.sentiment === 'negative' ? 'sent-neg' : 'sent-neu';
                return `
        <div class="review-card panel" data-id="${r.id}">
            <div class="review-header">
                <span class="review-platform">${icon} ${r.platform || ''}</span>
                <span class="review-stars ${r.rating <= 2 ? 'stars-low' : ''}">${stars}</span>
                <span class="review-date">${date}</span>
                ${r.sentiment ? `<span class="sentiment-badge ${sentClass}">${r.sentiment}</span>` : ''}
            </div>
            <div class="review-author">${r.author || 'Аноним'}</div>
            <div class="review-text">${r.text || ''}</div>
            ${r.reply_text ? `<div class="review-reply"><span class="reply-label">Ответ:</span> ${r.reply_text}</div>` : ''}
            <div class="review-actions">
                <button class="btn sm" onclick="generateReply(${r.id})">✨ AI-ответ</button>
                ${!r.reply_text ? `<button class="btn sm primary" onclick="openReplyForm(${r.id})">Ответить</button>` : ''}
            </div>
            <div class="reply-form" id="reply-form-${r.id}" style="display:none;">
                <textarea id="reply-text-${r.id}" rows="3" placeholder="Введите ответ..."></textarea>
                <div class="form-btns">
                    <button class="btn primary sm" onclick="submitReply(${r.id})">Отправить</button>
                    <button class="btn sm" onclick="closeReplyForm(${r.id})">Отмена</button>
                </div>
            </div>
        </div>`;
    }).join('');
}

function openReplyForm(id) {
    document.getElementById(`reply-form-${id}`).style.display = 'block';
}
function closeReplyForm(id) {
    document.getElementById(`reply-form-${id}`).style.display = 'none';
}

async function generateReply(id) {
    showToast('Генерируем ответ...');
    try {
        const data = await API.reviews.generateReply(id);
        const ta = document.getElementById(`reply-text-${id}`);
        if (ta) {
            ta.value = data.reply_text || data.text || '';
            document.getElementById(`reply-form-${id}`).style.display = 'block';
        } else {
            showToast(data.reply_text || data.text || 'Готово');
        }
    } catch (err) { showToast('Ошибка: ' + err.message); }
}

async function submitReply(id) {
    const text = document.getElementById(`reply-text-${id}`).value.trim();
    if (!text) { showToast('Введите текст ответа'); return; }
    try {
        await API.reviews.reply(id, text);
        showToast('Ответ отправлен!');
        await loadReviews();
    } catch (err) { showToast('Ошибка: ' + err.message); }
}

/* ─── Аналитика ─── */
async function loadAnalytics() {
    try {
        const ts = await API.reviews.timeseries(30);
        renderRatingChart(ts);
    } catch (_) {}

    if (currentUser.role === 'premium') {
        document.getElementById('premium-analytics').style.display = 'block';
        try {
            const sent = await API.reviews.sentiment();
            renderSentimentChart(sent);
        } catch (_) {}
    }
}

function renderRatingChart(data) {
    const ctx = document.getElementById('rating-chart');
    if (!ctx) return;
    if (ratingChart) ratingChart.destroy();

    const labels = (data || []).map(d => d.date || d.day || '');
    const values = (data || []).map(d => d.avg_rating || d.rating || 0);

    ratingChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels,
            datasets: [{
                label: 'Средний рейтинг',
                data: values,
                borderColor: '#c9a84c',
                backgroundColor: 'rgba(201,168,76,0.12)',
                tension: 0.4,
                fill: true,
                pointBackgroundColor: '#c9a84c',
            }]
        },
        options: {
            responsive: true,
            plugins: { legend: { labels: { color: '#d4c5a9' } } },
            scales: {
                x: { ticks: { color: '#8a7a6a' }, grid: { color: 'rgba(255,255,255,0.05)' } },
                y: { min: 0, max: 5, ticks: { color: '#8a7a6a' }, grid: { color: 'rgba(255,255,255,0.05)' } }
            }
        }
    });
}

function renderSentimentChart(data) {
    const ctx = document.getElementById('sentiment-chart');
    if (!ctx) return;
    if (sentimentChart) sentimentChart.destroy();

    sentimentChart = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: ['Позитивные', 'Негативные', 'Нейтральные'],
            datasets: [{
                data: [data.positive || 0, data.negative || 0, data.neutral || 0],
                backgroundColor: ['#2e7d5b', '#b3403a', '#7f8c8d'],
                borderWidth: 0,
            }]
        },
        options: {
            responsive: true,
            plugins: { legend: { labels: { color: '#d4c5a9' } } }
        }
    });
}

async function generateReport() {
    const btn = document.getElementById('gen-report-btn');
    const block = document.getElementById('report-block');
    btn.disabled = true;
    btn.textContent = 'Генерируем...';
    block.innerHTML = '<div class="loading-dots"><span></span><span></span><span></span></div>';
    try {
        const data = await API.reviews.report();
        block.innerHTML = `<div class="report-text">${(data.report || data.text || 'Нет данных').replace(/\n/g, '<br>')}</div>`;
    } catch (err) {
        block.innerHTML = `<div class="form-error visible">${err.message}</div>`;
    }
    btn.disabled = false;
    btn.textContent = 'Сгенерировать отчёт';
}

/* ─── Подписка ─── */
function renderSubscriptionPanel() {
    const panel = document.getElementById('subscription-panel');
    if (!panel) return;

    if (currentUser.role === 'premium') {
        panel.innerHTML = `
            <div class="plan-badge premium">👑 Premium активен</div>
            <ul class="plan-features">
                <li>✓ Неограниченные платформы</li>
                <li>✓ AI-ответы без лимита</li>
                <li>✓ Анализ тональности</li>
                <li>✓ Отчёты по жалобам</li>
            </ul>`;
    } else {
        panel.innerHTML = `
            <div class="plan-badge free">Бесплатный план</div>
            <ul class="plan-features">
                <li>✓ 1 платформа</li>
                <li>✓ 10 AI-ответов в месяц</li>
                <li>✗ Анализ тональности</li>
                <li>✗ Отчёты по жалобам</li>
            </ul>
            <button class="btn primary" id="upgrade-btn" style="margin-top:16px;width:100%;justify-content:center;">
                👑 Перейти на Premium
            </button>`;
        document.getElementById('upgrade-btn').addEventListener('click', async () => {
            try {
                const data = await API.billing.createLink();
                if (data.url) window.open(data.url, '_blank');
                else showToast('Ссылка на оплату недоступна');
            } catch (err) { showToast('Ошибка: ' + err.message); }
        });
    }
}