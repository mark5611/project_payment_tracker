<template>
    <main class="container py-4">
        <ul class="nav nav-tabs mb-4">
            <li class="nav-item">
                <button type="button" class="nav-link" :class="{ active: activeTab === 'entry' }" @click="activeTab = 'entry'">
                    New Entry
                </button>
            </li>
            <li class="nav-item">
                <button type="button" class="nav-link" :class="{ active: activeTab === 'saved' }" @click="activeTab = 'saved'">
                    Saved Entries
                    <span class="badge rounded-pill text-bg-secondary ms-1" v-if="jobs.length">{{ jobs.length }}</span>
                </button>
            </li>
        </ul>

        <div class="alert alert-danger" role="alert" v-if="error">{{ error }}</div>
        <div class="alert alert-success" role="alert" v-if="savedMessage">{{ savedMessage }}</div>

        <!-- New entry -->
        <form v-if="activeTab === 'entry'" novalidate @submit.prevent="saveJob">
            <div class="mb-3">
                <label for="taskName" class="form-label">Task Name <span class="text-danger">*</span></label>
                <textarea
                    id="taskName"
                    class="form-control"
                    :class="{ 'is-invalid': showError('taskName') }"
                    rows="2"
                    v-model="taskName"
                ></textarea>
                <ul class="invalid-feedback mb-0" v-if="showError('taskName')">
                    <li>{{ fieldErrors.taskName }}</li>
                </ul>
            </div>

            <div class="row g-4 mb-3">
                <div class="col-md-6">
                    <label for="completionDate" class="form-label">Task Completion Date <span class="text-danger">*</span></label>
                    <input
                        type="date"
                        id="completionDate"
                        class="form-control"
                        :class="{ 'is-invalid': showError('completionDate') }"
                        v-model="completionDate"
                    >
                    <ul class="invalid-feedback mb-0" v-if="showError('completionDate')">
                        <li>{{ fieldErrors.completionDate }}</li>
                    </ul>
                </div>
                <div class="col-md-6">
                    <label for="quantity" class="form-label">Quantity <span class="text-danger">*</span></label>
                    <input
                        type="number"
                        id="quantity"
                        class="form-control"
                        :class="{ 'is-invalid': showError('quantity') }"
                        min="1"
                        step="1"
                        v-model="quantity"
                    >
                    <ul class="invalid-feedback mb-0" v-if="showError('quantity')">
                        <li>{{ fieldErrors.quantity }}</li>
                    </ul>
                </div>
            </div>

            <div class="mb-3">
                <label for="price" class="form-label">Price <span class="text-danger">*</span></label>
                <div class="input-group" :class="{ 'has-validation': showError('price') }">
                    <input
                        type="number"
                        id="price"
                        class="form-control"
                        :class="{ 'is-invalid': showError('price') }"
                        min="0"
                        step="0.01"
                        placeholder="0.00"
                        v-model="priceInput"
                        @keydown.enter.prevent="submitPrice"
                    >
                    <select id="currency" class="form-select flex-grow-0 w-auto" v-model="currency">
                        <option v-for="c in CURRENCIES" :key="c.code" :value="c.code">{{ c.label }}</option>
                    </select>
                    <button type="button" id="submitPrice" class="btn btn-outline-primary" @click="submitPrice">Set Price</button>
                    <ul class="invalid-feedback mb-0" v-if="showError('price')">
                        <li>{{ fieldErrors.price }}</li>
                    </ul>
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

            <section id="summary" class="card my-4">
                <div class="card-header">Summary</div>
                <div class="card-body">
                    <dl class="row mb-0">
                        <dt class="col-sm-4 fw-normal text-body-secondary">Task Name</dt>
                        <dd class="col-sm-8">{{ taskName.trim() || '—' }}</dd>
                        <dt class="col-sm-4 fw-normal text-body-secondary">Completion Date</dt>
                        <dd class="col-sm-8">{{ completionDate || '—' }}</dd>
                        <dt class="col-sm-4 fw-normal text-body-secondary">Price</dt>
                        <dd class="col-sm-8">{{ setPrice ? formatPrice(setPrice.amount, setPrice.currency) : '—' }}</dd>
                        <dt class="col-sm-4 fw-normal text-body-secondary">Quantity</dt>
                        <dd class="col-sm-8">{{ quantity || '—' }}</dd>
                        <dt class="col-sm-4 fw-normal text-body-secondary">Total</dt>
                        <dd class="col-sm-8 mb-0 fw-bold">{{ total }}</dd>
                    </dl>
                </div>
            </section>

            <button type="submit" id="saveJob" class="btn btn-primary btn-lg" :disabled="saving">
                <span class="spinner-border spinner-border-sm me-2" v-if="saving"></span>
                {{ saving ? 'Saving…' : 'Save Entry' }}
            </button>
        </form>

        <!-- Saved entries -->
        <section id="jobs" v-else>
            <p class="text-body-secondary" v-if="!jobs.length">No saved entries yet.</p>
            <ul class="list-group" v-else>
                <li class="list-group-item d-flex justify-content-between align-items-center gap-2" v-for="job in jobs" :key="job.id">
                    <div>
                        <div class="fw-semibold">{{ job.task_name }}</div>
                        <small class="text-body-secondary">
                            {{ job.completion_date }} · {{ job.quantity }} × {{ formatPrice(job.unit_price, job.currency) }}
                        </small>
                    </div>
                    <div class="d-flex align-items-center gap-3">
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
const REQUIRED = 'This field is required';

const activeTab = ref('entry');

const taskName = ref('');
const completionDate = ref('');
const priceInput = ref('');
const currency = ref(loadLastCurrency());
const quantity = ref(1);
const setPrice = ref(null); // { amount, currency }

const quickPrices = ref([]);
const jobs = ref([]);
const saving = ref(false);
const submitted = ref(false); // field errors are shown only after the first save attempt
const error = ref('');
const savedMessage = ref('');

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

const fieldErrors = computed(() => {
    const errors = {};
    if (taskName.value.trim() === '') {
        errors.taskName = REQUIRED;
    }
    if (completionDate.value === '') {
        errors.completionDate = REQUIRED;
    }
    if (setPrice.value === null) {
        errors.price = 'Enter a price and click Set Price, or pick a saved price';
    }
    if (!(qty.value > 0)) {
        errors.quantity = 'Quantity must be at least 1';
    }
    return errors;
});

function showError(field) {
    return submitted.value && fieldErrors.value[field] !== undefined;
}

async function run(action, failMessage) {
    error.value = '';
    try {
        await action();
    }
    catch (e) {
        console.error(e);
        error.value = failMessage;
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
    }, 'Sorry, the price could not be saved as a quick price. Please try again.');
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
    }, 'Sorry, the quick price could not be removed. Please try again.');
}

function saveJob() {
    submitted.value = true;
    savedMessage.value = '';
    if (Object.keys(fieldErrors.value).length > 0) {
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
        savedMessage.value = `"${job.task_name}" was saved.`;

        // Clear the form for the next entry (currency is kept)
        taskName.value = '';
        priceInput.value = '';
        setPrice.value = null;
        quantity.value = 1;
        submitted.value = false;
    }, 'Sorry, there was an error saving the entry. Please try again.').finally(() => {
        saving.value = false;
    });
}

function removeJob(job) {
    run(async () => {
        await api.deleteJob(job.id);
        jobs.value = jobs.value.filter(j => j.id !== job.id);
    }, 'Sorry, the entry could not be deleted. Please try again.');
}

// Switching tabs clears the old messages
watch(activeTab, () => {
    error.value = '';
    savedMessage.value = '';
});

onMounted(() => {
    run(async () => {
        const [prices, savedJobs] = await Promise.all([api.listQuickPrices(), api.listJobs()]);
        quickPrices.value = prices;
        jobs.value = savedJobs;
    }, 'Sorry, the saved data could not be loaded. Please try again.');
});
</script>
