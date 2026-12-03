// Shared state and helpers used by every tab
import { ref } from 'vue';
import { api, getToken, setToken, setUnauthorizedHandler } from './api.js';
import { dateLocale, i18n, t } from './i18n.js';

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
export const workers = ref([]); // admin only: the company's memberships ({ id, username, status, ... })
export const companies = ref([]); // worker only: invites and companies ({ company_id, company_name, status, ... })

// Logged-in user: { id, username, email, role, company_id, company_name (admins only) }, or null
export const currentUser = ref(null);
// True until we know whether a saved sign-in is still valid
export const checkingLogin = ref(true);

export const error = ref('');
export const successMessage = ref('');
// Admins: entries from workers that arrived since the page was last looked at
export const newEntryCount = ref(0);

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
    newEntryCount.value = 0;
}

// Runs an API action and shows a friendly message if it fails
export async function run(action, failMessage) {
    error.value = '';
    actionsRunning += 1;
    try {
        await action();
        return true;
    }
    catch (e) {
        console.error(e);
        error.value = failMessage;
        return false;
    }
    finally {
        actionsRunning -= 1;
    }
}

// ---------- Loading and keeping up to date ----------

const CHECK_EVERY_MS = 15_000;
let actionsRunning = 0; // while the user's own action is on its way, background updates wait
let lastVersion = null; // the server's change version the lists were loaded at
let checkTimer = null;
let checking = false;

// Jobs, payments and workers (admins) or companies (workers): the lists other people can change
async function fetchSharedLists() {
    const isAdmin = currentUser.value?.role === 'admin';
    const [savedJobs, savedPayments, savedWorkers, savedCompanies] = await Promise.all([
        api.listJobs(),
        api.listPayments(),
        isAdmin ? api.listWorkers() : null,
        isAdmin ? null : api.listCompanies(),
    ]);
    return { savedJobs, savedPayments, savedWorkers, savedCompanies };
}

// Swaps in fresh lists. Everything on screen is keyed by id (open groups, filters, the open job),
// so what the user is doing stays as it is; half-typed forms aren't touched.
function applySharedLists({ savedJobs, savedPayments, savedWorkers, savedCompanies }, countNew) {
    if (countNew && currentUser.value?.role === 'admin') {
        const known = new Set(jobs.value.map(job => job.id));
        newEntryCount.value += savedJobs.filter(job => !known.has(job.id)).length;
    }
    jobs.value = savedJobs;
    payments.value = savedPayments;
    if (savedWorkers) {
        workers.value = savedWorkers;
    }
    if (savedCompanies) {
        companies.value = savedCompanies;
    }
}

// Asks the server whether anything changed and, if so, reloads the shared lists
export async function checkForChanges() {
    if (!currentUser.value || checking || actionsRunning > 0) {
        return;
    }
    checking = true;
    try {
        const { version } = await api.changes();
        if (version === lastVersion || !currentUser.value) {
            return;
        }
        const lists = await fetchSharedLists();
        // Skip if the user started an action meanwhile; the next check picks it up
        if (actionsRunning > 0 || !currentUser.value) {
            return;
        }
        applySharedLists(lists, lastVersion !== null);
        lastVersion = version;
    }
    catch (e) {
        // A missed check isn't worth an error message; the next one tries again
        console.error(e);
    }
    finally {
        checking = false;
    }
}

function onVisibilityChange() {
    if (document.visibilityState === 'visible') {
        checkForChanges();
    }
}

// Checks every 15 seconds while the page is visible, and straight away when the user comes back to it
export function startWatching() {
    stopWatching();
    checkTimer = setInterval(() => {
        if (document.visibilityState === 'visible') {
            checkForChanges();
        }
    }, CHECK_EVERY_MS);
    document.addEventListener('visibilitychange', onVisibilityChange);
}

export function stopWatching() {
    if (checkTimer !== null) {
        clearInterval(checkTimer);
        checkTimer = null;
    }
    document.removeEventListener('visibilitychange', onVisibilityChange);
    lastVersion = null;
}

export function loadAll() {
    return run(async () => {
        const isAdmin = currentUser.value?.role === 'admin';
        // Version first: a change made while the lists load is then picked up by the next check
        const { version } = await api.changes();
        const [savedJobs, savedPayments, extra] = await Promise.all([
            api.listJobs(),
            api.listPayments(),
            // Admins manage workers; workers have their companies, quick prices and detail cards
            isAdmin
                ? api.listWorkers()
                : Promise.all([api.listCompanies(), api.listQuickPrices(), api.listSavedDetails()]),
        ]);
        jobs.value = savedJobs;
        payments.value = savedPayments;
        if (isAdmin) {
            workers.value = extra;
        }
        else {
            [companies.value, quickPrices.value, savedDetails.value] = extra;
        }
        lastVersion = version;
    }, t('errors.load'));
}

// ---------- Sign-in ----------

function clearData() {
    jobs.value = [];
    quickPrices.value = [];
    payments.value = [];
    savedDetails.value = [];
    workers.value = [];
    companies.value = [];
    clearMessages();
}

// After "unpaid_changed": show the current state so the admin can check it before paying
export async function reloadSharedLists() {
    const { version } = await api.changes();
    applySharedLists(await fetchSharedLists(), false);
    lastVersion = version;
}

function signedIn(result) {
    setToken(result.token);
    currentUser.value = result.user;
    clearData();
    loadAll();
    startWatching();
    syncLanguage();
}

// Emails are written in the account's language: keep it the same as the language shown here
export function syncLanguage() {
    const shown = i18n.global.locale.value;
    if (currentUser.value && currentUser.value.language !== shown) {
        api.updateAccount({ language: shown })
            .then(user => {
                currentUser.value = user;
            })
            .catch(e => {
                console.error(e);
            });
    }
}

function signedOut() {
    stopWatching();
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
            startWatching();
            syncLanguage();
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

export async function login(username, password) {
    signedIn(await api.login({ username, password }));
}

export async function registerWorker(username, email, password) {
    signedIn(await api.registerWorker({
        username,
        email: email || null,
        password,
        language: i18n.global.locale.value,
    }));
}

// From the link in a "forgot password" email: sets the new password and signs in
export async function resetPassword(token, password) {
    signedIn(await api.resetPassword(token, password));
}

export async function registerCompany(companyName, username, email, password) {
    signedIn(await api.register({
        company_name: companyName,
        username,
        email: email || null,
        password,
        language: i18n.global.locale.value,
    }));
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
