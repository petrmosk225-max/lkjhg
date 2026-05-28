/* api.js — единый HTTP-клиент для OmniVox
   BASE_URL берётся из мета-тега или дефолт localhost:8000 */

const BASE_URL = (
    document.querySelector('meta[name="api-url"]') ? .content ||
    window.location.origin
).replace(/\/$/, '');

function getToken() { return localStorage.getItem('ov_token'); }

function setToken(t) { localStorage.setItem('ov_token', t); }

function clearToken() { localStorage.removeItem('ov_token'); }

async function apiFetch(path, opts = {}) {
    const token = getToken();
    const headers = { 'Content-Type': 'application/json', ...(opts.headers || {}) };
    if (token) headers['Authorization'] = `Bearer ${token}`;

    const res = await fetch(`${BASE_URL}${path}`, {...opts, headers });

    if (res.status === 401) {
        clearToken();
        window.location.href = '/auth';
        return;
    }

    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
    return data;
}

const API = {
    auth: {
        login: (email, password) => apiFetch('/api/v1/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),
        register: (email, password) => apiFetch('/api/v1/auth/register', { method: 'POST', body: JSON.stringify({ email, password }) }),
        me: () => apiFetch('/api/v1/auth/me'),
    },
    companies: {
        list: () => apiFetch('/api/v1/companies'),
        add: (source_url, platform) => apiFetch('/api/v1/companies', { method: 'POST', body: JSON.stringify({ source_url, platform }) }),
        remove: (id) => apiFetch(`/api/v1/companies/${id}`, { method: 'DELETE' }),
    },
    reviews: {
        list: (params = {}) => {
            const q = new URLSearchParams();
            if (params.platform) q.set('platform', params.platform);
            if (params.sort) q.set('sort', params.sort);
            if (params.min_rating) q.set('min_rating', params.min_rating);
            return apiFetch(`/api/v1/reviews?${q}`);
        },
        reply: (id, reply_text) => apiFetch(`/api/v1/reviews/${id}/reply`, { method: 'POST', body: JSON.stringify({ reply_text }) }),
        generateReply: (id) => apiFetch(`/api/v1/reviews/${id}/generate-reply`, { method: 'POST' }),
        sentiment: () => apiFetch('/api/v1/reviews/analytics/sentiment'),
        timeseries: (days = 30) => apiFetch(`/api/v1/reviews/analytics/rating-timeseries?days=${days}`),
        report: () => apiFetch('/api/v1/reviews/analytics/complaints-report', { method: 'POST' }),
    },
    billing: {
        createLink: () => apiFetch('/api/v1/billing/subscribe-url', { method: 'POST' }),
    },
};

/* Утилита: toast-уведомление */
function showToast(msg, duration = 3000) {
    const c = document.getElementById('toast-container');
    if (!c) return;
    const t = document.createElement('div');
    t.className = 'toast';
    t.textContent = msg;
    c.appendChild(t);
    setTimeout(() => {
        t.classList.add('out');
        setTimeout(() => t.remove(), 350);
    }, duration);
}

/* Утилита: звук нажатия */
function playClick() {
    try {
        const ctx = new(window.AudioContext || window.webkitAudioContext)();
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.frequency.setValueAtTime(900, ctx.currentTime);
        osc.frequency.exponentialRampToValueAtTime(400, ctx.currentTime + 0.08);
        gain.gain.setValueAtTime(0.08, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.08);
        osc.start();
        osc.stop(ctx.currentTime + 0.08);
    } catch (_) {}
}

/* Градиентный блик за мышкой для всех .btn */
document.addEventListener('mousemove', (e) => {
    document.querySelectorAll('.btn').forEach(btn => {
        const r = btn.getBoundingClientRect();
        const x = ((e.clientX - r.left) / r.width) * 100;
        const y = ((e.clientY - r.top) / r.height) * 100;
        btn.style.setProperty('--mx', x);
        btn.style.setProperty('--my', y);
    });
});

document.addEventListener('click', (e) => {
    if (e.target.closest('.btn, button')) playClick();
});