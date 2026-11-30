<template>
    <main class="container py-4" style="max-width: 560px;">
        <h1 class="h3 mb-4">Add New Completed Job Entry</h1>

        <div class="mb-3">
            <label for="taskName" class="form-label fw-semibold">Task Name</label>
            <textarea id="taskName" class="form-control" rows="2" v-model="taskName" placeholder="Task name"></textarea>
        </div>

        <div class="mb-3">
            <label for="completionDate" class="form-label fw-semibold">Task Completion Date</label>
            <input type="date" id="completionDate" class="form-control" v-model="completionDate">
        </div>

        <div class="mb-3">
            <label for="price" class="form-label fw-semibold">Price</label>
            <div class="input-group">
                <input
                    type="number"
                    id="price"
                    class="form-control"
                    min="0"
                    step="0.01"
                    placeholder="0.00"
                    v-model="priceInput"
                    @keydown.enter="submitPrice"
                >
                <select id="currency" class="form-select flex-grow-0 w-auto" v-model="currency">
                    <option v-for="c in CURRENCIES" :key="c.code" :value="c.code">{{ c.label }}</option>
                </select>
                <button type="button" id="submitPrice" class="btn btn-outline-primary" @click="submitPrice">Set Price</button>
            </div>
            <div id="quickPrices" class="d-flex flex-wrap gap-2 mt-2" v-if="quickPrices.length">
                <button
                    v-for="p in quickPrices"
                    :key="p.id"
                    type="button"
                    class="btn btn-sm btn-outline-secondary d-inline-flex align-items-center gap-2"
                    @click="selectPrice(p)"
                >
                    {{ formatPrice(p.amount, p.currency) }}
                    <span class="remove" title="Remove" @click.stop="removeQuickPrice(p)">×</span>
                </button>
            </div>
        </div>

        <div class="mb-3">
            <label for="quantity" class="form-label fw-semibold">Quantity</label>
            <input type="number" id="quantity" class="form-control" min="1" step="1" v-model="quantity">
        </div>

        <section id="summary" class="card mt-4">
            <div class="card-body">
                <h2 class="card-title h5">Summary</h2>
                <dl class="row mb-0">
                    <dt class="col-5">Task Name</dt><dd class="col-7">{{ taskName.trim() || '—' }}</dd>
                    <dt class="col-5">Completion Date</dt><dd class="col-7">{{ completionDate || '—' }}</dd>
                    <dt class="col-5">Price</dt><dd class="col-7">{{ setPrice ? formatPrice(setPrice.amount, setPrice.currency) : '—' }}</dd>
                    <dt class="col-5">Quantity</dt><dd class="col-7">{{ quantity || '—' }}</dd>
                    <dt class="col-5">Total</dt><dd class="col-7 mb-0 fw-bold">{{ total }}</dd>
                </dl>
            </div>
        </section>

        <button type="button" id="saveJob" class="btn btn-primary w-100 mt-3" :disabled="!canSave || saving" @click="saveJob">
            <span class="spinner-border spinner-border-sm me-2" v-if="saving"></span>
            {{ saving ? 'Saving…' : 'Save Entry' }}
        </button>
        <div class="alert alert-danger mt-3" v-if="error">{{ error }}</div>

        <section id="jobs" class="mt-4" v-if="jobs.length">
            <h2 class="h5">Saved Entries</h2>
            <ul class="list-group">
                <li class="list-group-item d-flex justify-content-between align-items-center gap-2" v-for="job in jobs" :key="job.id">
                    <div>
                        <div class="fw-semibold">{{ job.task_name }}</div>
                        <small class="text-body-secondary">
                            {{ job.completion_date }} · {{ job.quantity }} × {{ formatPrice(job.unit_price, job.currency) }}
                        </small>
                    </div>
                    <div class="d-flex align-items-center gap-2">
                        <span class="badge text-bg-primary">{{ formatPrice(job.total, job.currency) }}</span>
                        <button type="button" class="btn-close" title="Delete" aria-label="Delete" @click="removeJob(job)"></button>
                    </div>
                </li>
            </ul>
        </section>
    </main>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue';
import { api } from './api.js';

// Stored as ISO codes in the database, shown as symbols in the UI
const CURRENCIES = [
    { code: 'HUF', label: 'HUF', symbol: 'Ft' },
    { code: 'EUR', label: '€', symbol: '€' },
    { code: 'USD', label: '$', symbol: '$' },
];
const SYMBOL_TO_CODE = { 'Ft': 'HUF', '€': 'EUR', '$': 'USD' };

const taskName = ref('');
const completionDate = ref('');
const priceInput = ref('');
const currency = ref(loadLastCurrency());
const quantity = ref(1);
const setPrice = ref(null); // { amount, currency }

const quickPrices = ref([]);
const jobs = ref([]);
const saving = ref(false);
const error = ref('');

function loadLastCurrency() {
    try {
        const stored = JSON.parse(localStorage.getItem('lastCurrency'));
        // Older versions stored the symbol ('Ft', '€', '$')
        const code = SYMBOL_TO_CODE[stored] ?? stored;
        if (CURRENCIES.some(c => c.code === code)) {
            return code;
        }
    }
    catch (e) {
    }
    return 'HUF';
}

// Last used currency becomes the default
watch(currency, value => {
    try {
        localStorage.setItem('lastCurrency', JSON.stringify(value));
    }
    catch (e) {
    }
});

function formatPrice(amount, code) {
    const symbol = CURRENCIES.find(c => c.code === code)?.symbol ?? code;
    return `${Number(amount).toFixed(2)} ${symbol}`;
}

const qty = computed(() => {
    return parseInt(quantity.value, 10);
});

const total = computed(() => {
    if (setPrice.value && qty.value > 0) {
        return formatPrice(Number(setPrice.value.amount) * qty.value, setPrice.value.currency);
    }
    return '—';
});

const canSave = computed(() => {
    return taskName.value.trim() !== '' && completionDate.value !== '' && setPrice.value !== null && qty.value > 0;
});

async function run(action) {
    error.value = '';
    try {
        await action();
    }
    catch (e) {
        error.value = e.message;
    }
}

function submitPrice() {
    const amount = parseFloat(priceInput.value);
    if (isNaN(amount) || amount < 0) {
        return;
    }
    const price = { amount: amount.toFixed(2), currency: currency.value };
    setPrice.value = price;

    run(async () => {
        const saved = await api.addQuickPrice(price);
        if (!quickPrices.value.some(p => p.id === saved.id)) {
            quickPrices.value.push(saved);
        }
    });
}

function selectPrice(p) {
    priceInput.value = Number(p.amount).toFixed(2);
    currency.value = p.currency;
    setPrice.value = { amount: p.amount, currency: p.currency };
}

function removeQuickPrice(p) {
    run(async () => {
        await api.deleteQuickPrice(p.id);
        quickPrices.value = quickPrices.value.filter(q => q.id !== p.id);
    });
}

function saveJob() {
    if (!canSave.value) {
        return;
    }
    saving.value = true;
    run(async () => {
        const job = await api.createJob({
            task_name: taskName.value.trim(),
            completion_date: completionDate.value,
            unit_price: setPrice.value.amount,
            currency: setPrice.value.currency,
            quantity: qty.value,
        });
        jobs.value.unshift(job);

        // Clear the form for the next entry (currency is kept)
        taskName.value = '';
        priceInput.value = '';
        setPrice.value = null;
        quantity.value = 1;
    }).finally(() => {
        saving.value = false;
    });
}

function removeJob(job) {
    run(async () => {
        await api.deleteJob(job.id);
        jobs.value = jobs.value.filter(j => j.id !== job.id);
    });
}

onMounted(() => {
    run(async () => {
        const [prices, savedJobs] = await Promise.all([api.listQuickPrices(), api.listJobs()]);
        quickPrices.value = prices;
        jobs.value = savedJobs;
    });
});
</script>
