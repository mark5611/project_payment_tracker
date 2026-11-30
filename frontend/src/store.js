// Shared state and helpers used by every tab
import { ref } from 'vue';
import { api } from './api.js';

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
    return new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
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
        const [prices, savedJobs, savedPayments, details] = await Promise.all([
            api.listQuickPrices(),
            api.listJobs(),
            api.listPayments(),
            api.listSavedDetails(),
        ]);
        quickPrices.value = prices;
        jobs.value = savedJobs;
        payments.value = savedPayments;
        savedDetails.value = details;
    }, 'Sorry, the saved data could not be loaded. Please try again.');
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
