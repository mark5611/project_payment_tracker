// Shared state and helpers used by every tab
import { ref } from 'vue';
import { api, getToken, setToken, setUnauthorizedHandler } from './api.js';
import { dateLocale, t } from './i18n.js';

// Stored as ISO codes in the database, shown as symbols in the UI
export const CURRENCIES = [
    { code: 'HUF', label: 'HUF', symbol: 'Ft' },
    { code: 'EUR', label: '€', symbol: '€' },
    { code: 'USD', label: '$', symbol: '$' },
];

export const jobs = ref([]);
export const quickPrices = ref([]);
export const payments = ref([]);
export const savedDetails = ref([]);
export const workers = ref([]); // admin only

// Logged-in user: { id, username, email, role, company_id, company_name }, or null
export const currentUser = ref(null);
// True until we know whether a saved sign-in is still valid
export const checkingLogin = ref(true);

export const error = ref('');
export const successMessage = ref('');

// 300.00 -> "300", 300.15 -> "300.15", 4120 -> "4 120", 24132.12 -> "24 132.12"
// Uses non-breaking spaces so a price never wraps onto two lines
export function formatAmount(amount) {
    const [whole, decimals] = Number(amount).toFixed(2).split('.');
    const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
    if (decimals === '00') {
        return grouped;
    }
    return `${grouped}.${decimals}`;
}

export function formatPrice(amount, code) {
    const symbol = CURRENCIES.find(c => c.code === code)?.symbol ?? code;
    return `${formatAmount(amount)} ${symbol}`;
}

// Totals per currency, e.g. "4500.00 Ft + 25.00 €"
export function formatTotals(jobList) {
    const sums = {};
    for (const job of jobList) {
        sums[job.currency] = (sums[job.currency] ?? 0) + Number(job.total);
    }
    const parts = Object.entries(sums).map(([code, sum]) => {
        return formatPrice(sum, code);
    });
    return parts.join(' + ') || '—';
}

export function formatDateTime(iso) {
    return new Date(iso).toLocaleString(dateLocale(), { dateStyle: 'medium', timeStyle: 'short' });
}

export function clearMessages() {
    error.value = '';
    successMessage.value = '';
}

// Runs an API action and shows a friendly message if it fails
export async function run(action, failMessage) {
    error.value = '';
    try {
        await action();
        return true;
    }
    catch (e) {
        console.error(e);
        error.value = failMessage;
        return false;
    }
}

export function loadAll() {
    return run(async () => {
        const isAdmin = currentUser.value?.role === 'admin';
        const [savedJobs, savedPayments, extra] = await Promise.all([
            api.listJobs(),
            api.listPayments(),
            // Admins manage workers; workers have their own quick prices and detail cards
            isAdmin ? api.listWorkers() : Promise.all([api.listQuickPrices(), api.listSavedDetails()]),
        ]);
        jobs.value = savedJobs;
        payments.value = savedPayments;
        if (isAdmin) {
            workers.value = extra;
        }
        else {
            [quickPrices.value, savedDetails.value] = extra;
        }
    }, t('errors.load'));
}

// ---------- Sign-in ----------

function clearData() {
    jobs.value = [];
    quickPrices.value = [];
    payments.value = [];
    savedDetails.value = [];
    workers.value = [];
    clearMessages();
}

function signedIn(result) {
    setToken(result.token);
    currentUser.value = result.user;
    clearData();
    loadAll();
}

function signedOut() {
    setToken(null);
    currentUser.value = null;
    clearData();
}

setUnauthorizedHandler(signedOut);

// On page load: reuse a saved sign-in if the server still accepts it
export async function restoreLogin() {
    checkingLogin.value = true;
    try {
        if (getToken()) {
            // Swap the saved token for a new one, so an old copy of it stops working
            const result = await api.refresh();
            setToken(result.token);
            currentUser.value = result.user;
            loadAll();
        }
    }
    catch (e) {
        if (e.status !== 401) {
            console.error(e);
            error.value = t('errors.server');
        }
    }
    finally {
        checkingLogin.value = false;
    }
}

// Passwords: at least this long (the server checks the same)
export const PASSWORD_MIN = 8;
export const PASSWORD_MAX = 128;

export async function login(companyName, username, password) {
    signedIn(await api.login({ company_name: companyName, username, password }));
}

export async function registerCompany(companyName, username, email, password) {
    signedIn(await api.register({ company_name: companyName, username, email: email || null, password }));
}

// Sets or changes your own password. Other devices are logged out; this one gets a new token.
export async function changePassword(currentPassword, newPassword) {
    const result = await api.changePassword({ current_password: currentPassword || null, new_password: newPassword });
    setToken(result.token);
    currentUser.value = result.user;
}

export async function logout() {
    try {
        await api.logout();
    }
    catch (e) {
        // Already signed out on the server; sign out here anyway
        console.error(e);
    }
    signedOut();
}

// Small wrapper so localStorage problems never break the page
export function loadSetting(key, fallback) {
    try {
        const value = JSON.parse(localStorage.getItem(key));
        return value ?? fallback;
    }
    catch (e) {
        return fallback;
    }
}

export function saveSetting(key, value) {
    try {
        localStorage.setItem(key, JSON.stringify(value));
    }
    catch (e) {
    }
}
