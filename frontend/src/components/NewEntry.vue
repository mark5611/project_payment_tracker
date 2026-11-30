<template>
    <form novalidate @submit.prevent="saveJob">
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
</template>

<script setup>
import { computed, ref, watch } from 'vue';
import { api } from '../api.js';
import {
    CURRENCIES,
    formatPrice,
    jobs,
    loadSetting,
    quickPrices,
    run,
    saveSetting,
    successMessage,
} from '../store.js';

const SYMBOL_TO_CODE = { 'Ft': 'HUF', '€': 'EUR', '$': 'USD' };
const REQUIRED = 'This field is required';

const taskName = ref('');
const completionDate = ref(todayString());
const priceInput = ref('');
const currency = ref(loadLastCurrency());
const quantity = ref(1);
const setPrice = ref(null); // { amount, currency }

const saving = ref(false);
const submitted = ref(false); // field errors are shown only after the first save attempt

// Today's date as YYYY-MM-DD in local time (toISOString would use UTC and can be off by a day)
function todayString() {
    const now = new Date();
    const month = String(now.getMonth() + 1).padStart(2, '0');
    const day = String(now.getDate()).padStart(2, '0');
    return `${now.getFullYear()}-${month}-${day}`;
}

function loadLastCurrency() {
    const stored = loadSetting('lastCurrency', 'HUF');
    // Older versions stored the symbol ('Ft', '€', '$')
    const code = SYMBOL_TO_CODE[stored] ?? stored;
    if (CURRENCIES.some(c => c.code === code)) {
        return code;
    }
    return 'HUF';
}

// Last used currency becomes the default
watch(currency, value => {
    saveSetting('lastCurrency', value);
});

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
    successMessage.value = '';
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
        successMessage.value = `"${job.task_name}" was saved.`;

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
</script>
