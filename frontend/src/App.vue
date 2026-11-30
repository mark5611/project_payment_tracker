<template>
    <h1>Add New Completed Job Entry</h1>

    <label for="taskName">Task Name</label>
    <textarea id="taskName" v-model="taskName" placeholder="Task name"></textarea>

    <label for="completionDate">Task Completion Date</label>
    <input type="date" id="completionDate" v-model="completionDate">

    <label for="price">Price</label>
    <div class="row">
        <input
            type="number"
            id="price"
            min="0"
            step="0.01"
            placeholder="0.00"
            v-model="priceInput"
            @keydown.enter="submitPrice"
        >
        <select id="currency" v-model="currency">
            <option v-for="c in CURRENCIES" :key="c.code" :value="c.code">{{ c.label }}</option>
        </select>
        <button type="button" id="submitPrice" @click="submitPrice">Set Price</button>
    </div>
    <div id="quickPrices" v-if="quickPrices.length">
        <button
            v-for="p in quickPrices"
            :key="p.id"
            type="button"
            @click="selectPrice(p)"
        >
            {{ formatPrice(p.amount, p.currency) }}
            <span class="remove" title="Remove" @click.stop="removeQuickPrice(p)">×</span>
        </button>
    </div>

    <label for="quantity">Quantity</label>
    <input type="number" id="quantity" min="1" step="1" v-model="quantity">

    <section id="summary">
        <h2>Summary</h2>
        <dl>
            <dt>Task Name</dt><dd>{{ taskName.trim() || '—' }}</dd>
            <dt>Completion Date</dt><dd>{{ completionDate || '—' }}</dd>
            <dt>Price</dt><dd>{{ setPrice ? formatPrice(setPrice.amount, setPrice.currency) : '—' }}</dd>
            <dt>Quantity</dt><dd>{{ quantity || '—' }}</dd>
            <dt>Total</dt><dd>{{ total }}</dd>
        </dl>
    </section>

    <button type="button" id="saveJob" :disabled="!canSave || saving" @click="saveJob">
        {{ saving ? 'Saving…' : 'Save Entry' }}
    </button>
    <p class="error" v-if="error">{{ error }}</p>

    <section id="jobs" v-if="jobs.length">
        <h2>Saved Entries</h2>
        <ul>
            <li v-for="job in jobs" :key="job.id">
                <span>
                    <strong>{{ job.task_name }}</strong> — {{ job.completion_date }}<br>
                    {{ job.quantity }} × {{ formatPrice(job.unit_price, job.currency) }}
                    = {{ formatPrice(job.total, job.currency) }}
                </span>
                <button type="button" title="Delete" @click="removeJob(job)">×</button>
            </li>
        </ul>
    </section>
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
