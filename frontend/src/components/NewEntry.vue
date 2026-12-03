<template>
    <!-- Not working for any company yet: nowhere to send an entry -->
    <div class="alert alert-info" role="status" v-if="!editing && !activeCompanies.length">
        {{ $t('entry.noCompanies') }}
    </div>
    <form novalidate @submit.prevent="saveJob" v-else>
        <!-- Which company the entry goes to (hidden when there is only one) -->
        <div class="mb-3" v-if="!editing && activeCompanies.length > 1">
            <label for="entryCompany" class="form-label">{{ $t('entry.company') }} <span class="text-danger">*</span></label>
            <select
                id="entryCompany"
                class="form-select"
                :class="{ 'is-invalid': showError('company') }"
                v-model="companyId"
            >
                <option :value="null" disabled>{{ $t('entry.chooseCompany') }}</option>
                <option v-for="c in activeCompanies" :key="c.company_id" :value="c.company_id">{{ c.company_name }}</option>
            </select>
            <ul class="invalid-feedback mb-0" v-if="showError('company')">
                <li>{{ fieldErrors.company }}</li>
            </ul>
        </div>
        <p class="text-body-secondary small mb-3" v-else-if="editing">{{ $t('entry.forCompany', { name: job.company_name }) }}</p>
        <div class="mb-3">
            <label for="taskName" class="form-label">{{ $t('common.taskName') }} <span class="text-danger">*</span></label>
            <textarea
                id="taskName"
                class="form-control"
                :class="{ 'is-invalid': showError('taskName') }"
                rows="2"
                :maxlength="MAX_TASK_NAME"
                v-model="taskName"
            ></textarea>
            <ul class="invalid-feedback mb-0" v-if="showError('taskName')">
                <li>{{ fieldErrors.taskName }}</li>
            </ul>
        </div>

        <div class="row g-4 mb-3">
            <div class="col-md-6">
                <label for="completionDate" class="form-label">{{ $t('entry.taskCompletionDate') }} <span class="text-danger">*</span></label>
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
                <label for="quantity" class="form-label">{{ $t('common.quantity') }} <span class="text-danger">*</span></label>
                <input
                    type="number"
                    id="quantity"
                    class="form-control"
                    :class="{ 'is-invalid': showError('quantity') }"
                    min="1"
                    :max="MAX_QUANTITY"
                    step="1"
                    v-model="quantity"
                >
                <ul class="invalid-feedback mb-0" v-if="showError('quantity')">
                    <li>{{ fieldErrors.quantity }}</li>
                </ul>
            </div>
        </div>

        <div class="mb-3">
            <label for="price" class="form-label">{{ $t('common.price') }} <span class="text-danger">*</span></label>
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
                <button type="button" id="submitPrice" class="btn btn-outline-primary" @click="submitPrice">{{ $t('entry.setPrice') }}</button>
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
                    <RemoveIcon :label="$t('entry.removeQuickPrice')" @click.stop="removeQuickPrice(p)" />
                </button>
            </div>
        </div>

        <div class="mb-3">
            <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
                <span class="form-label mb-0">{{ $t('common.customDetails') }}</span>
                <button type="button" class="btn btn-sm btn-outline-secondary" :disabled="atDetailLimit" @click="addDetail()">{{ $t('entry.addDetail') }}</button>
            </div>
            <div class="form-text mt-0 mb-2" v-if="atDetailLimit">{{ $t('entry.tooManyDetails', { max: MAX_DETAILS }) }}</div>

            <div class="mb-2" v-for="(detail, i) in details" :key="detail.key">
                <div class="input-group" :class="{ 'has-validation': showDetailError(detail) }">
                    <input
                        type="text"
                        class="form-control detail-label"
                        :class="{ 'is-invalid': showDetailError(detail) }"
                        :placeholder="$t('entry.labelPlaceholder')"
                        maxlength="100"
                        :aria-label="$t('entry.detailLabel', { n: i + 1 })"
                        v-model="detail.label"
                    >
                    <input
                        type="text"
                        class="form-control"
                        :placeholder="$t('entry.valuePlaceholder')"
                        maxlength="1000"
                        :aria-label="$t('entry.detailValue', { n: i + 1 })"
                        v-model="detail.value"
                    >
                    <button type="button" class="btn btn-outline-secondary" :title="$t('entry.removeDetail')" :aria-label="$t('entry.removeDetail')" @click="removeDetail(detail)">×</button>
                    <ul class="invalid-feedback mb-0" v-if="showDetailError(detail)">
                        <li>{{ $t('entry.needsLabel') }}</li>
                    </ul>
                </div>
            </div>

            <div v-if="savedDetails.length">
                <button type="button" class="btn btn-link btn-sm p-0 text-decoration-none d-inline-flex align-items-center gap-2" @click="showSaved = !showSaved">
                    <span class="chevron" :class="{ open: showSaved }"></span>
                    {{ $t(showSaved ? 'entry.hideSaved' : 'entry.showSaved', { n: savedDetails.length }) }}
                </button>
                <div id="savedDetails" class="d-flex flex-wrap gap-2 mt-2" v-if="showSaved">
                    <button
                        v-for="card in savedDetails"
                        :key="card.id"
                        type="button"
                        class="btn btn-sm d-inline-flex align-items-center gap-2 text-start"
                        :class="isSelected(card) ? 'btn-info' : 'btn-outline-info'"
                        :aria-pressed="isSelected(card)"
                        @click="toggleSavedDetail(card)"
                    >
                        <span><strong>{{ card.label }}:</strong> {{ card.value || '—' }}</span>
                        <RemoveIcon :label="$t('entry.deleteSavedDetail')" @click.stop="deleteSavedDetail(card)" />
                    </button>
                </div>
            </div>
        </div>

        <section id="summary" class="card my-4">
            <div class="card-header">{{ $t('entry.summary') }}</div>
            <div class="card-body">
                <dl class="row mb-0">
                    <dt class="col-sm-4 fw-normal text-body-secondary">{{ $t('common.taskName') }}</dt>
                    <dd class="col-sm-8">{{ taskName.trim() || '—' }}</dd>
                    <dt class="col-sm-4 fw-normal text-body-secondary">{{ $t('common.completionDate') }}</dt>
                    <dd class="col-sm-8">{{ completionDate || '—' }}</dd>
                    <dt class="col-sm-4 fw-normal text-body-secondary">{{ $t('common.price') }}</dt>
                    <dd class="col-sm-8">{{ setPrice ? formatPrice(setPrice.amount, setPrice.currency) : '—' }}</dd>
                    <dt class="col-sm-4 fw-normal text-body-secondary">{{ $t('common.quantity') }}</dt>
                    <dd class="col-sm-8">{{ quantity || '—' }}</dd>
                    <dt class="col-sm-4 fw-normal text-body-secondary">{{ $t('common.total') }}</dt>
                    <dd class="col-sm-8 fw-bold" :class="{ 'mb-0': !filledDetails.length }">{{ total }}</dd>
                    <template v-for="(detail, i) in filledDetails" :key="i">
                        <dt class="col-sm-4 fw-normal text-body-secondary">{{ detail.label }}</dt>
                        <dd class="col-sm-8" :class="{ 'mb-0': i === filledDetails.length - 1 }">{{ detail.value || '—' }}</dd>
                    </template>
                </dl>
            </div>
        </section>

        <div class="d-flex flex-wrap gap-2">
            <button type="submit" id="saveJob" class="btn btn-primary btn-lg" :disabled="saving">
                <span class="spinner-border spinner-border-sm me-2" v-if="saving"></span>
                {{ saving ? $t('entry.saving') : $t(editing ? 'entry.saveChanges' : 'entry.save') }}
            </button>
            <button type="button" class="btn btn-outline-secondary btn-lg" v-if="editing" :disabled="saving" @click="emit('cancel')">
                {{ $t('common.cancel') }}
            </button>
        </div>
    </form>
</template>

<script setup>
import { computed, ref, watch } from 'vue';
import { api } from '../api.js';
import { t } from '../i18n.js';
import RemoveIcon from './RemoveIcon.vue';
import {
    CURRENCIES,
    companies,
    error,
    formatAmount,
    formatPrice,
    jobs,
    loadSetting,
    quickPrices,
    run,
    savedDetails,
    saveSetting,
    successMessage,
} from '../store.js';

const props = defineProps({
    // An existing unpaid entry to edit; null = a new entry
    job: { type: Object, default: null },
});
const emit = defineEmits(['saved', 'cancel']);
const editing = props.job !== null;

const SYMBOL_TO_CODE = { 'Ft': 'HUF', '€': 'EUR', '$': 'USD' };

// ---------- Company ----------

const activeCompanies = computed(() => {
    return companies.value.filter(c => c.status === 'active');
});

// The last company used is the default; with only one company it's picked automatically
const companyId = ref(null);

function pickCompany() {
    const ids = activeCompanies.value.map(c => c.company_id);
    if (ids.includes(companyId.value)) {
        return;
    }
    if (ids.length === 1) {
        companyId.value = ids[0];
        return;
    }
    const last = loadSetting('lastCompany', null);
    companyId.value = ids.includes(last) ? last : null;
}

// Companies load with the page and can change (joining, leaving) while it's open
watch(activeCompanies, pickCompany, { immediate: true });

watch(companyId, value => {
    if (!editing && value !== null) {
        saveSetting('lastCompany', value);
    }
});

const taskName = ref(editing ? props.job.task_name : '');
const completionDate = ref(editing ? props.job.completion_date : todayString());
const priceInput = ref(editing ? Number(props.job.unit_price).toFixed(2) : '');
const currency = ref(editing ? props.job.currency : loadLastCurrency());
const quantity = ref(editing ? props.job.quantity : 1);
const setPrice = ref(editing ? { amount: props.job.unit_price, currency: props.job.currency } : null); // { amount, currency }

// Input limits, kept in step with the backend (models.py)
const MAX_TASK_NAME = 200;
const MAX_QUANTITY = 1000000;
const MAX_DETAILS = 20;

// Custom details on this entry: { key, label, value, sourceId } (sourceId = the saved card it came from)
let nextDetailKey = 1;
const details = ref(editing ? props.job.details.map(d => {
    const card = savedDetails.value.find(c => c.label === d.label && c.value === d.value);
    return { key: nextDetailKey++, label: d.label, value: d.value, sourceId: card?.id ?? null };
}) : []);
const showSaved = ref(loadSetting('showSavedDetails', true));

watch(showSaved, value => {
    saveSetting('showSavedDetails', value);
});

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

// Last used currency becomes the default for new entries (editing an old one doesn't change it)
watch(currency, value => {
    if (!editing) {
        saveSetting('lastCurrency', value);
    }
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

// Rows with a label (empty rows are ignored when saving)
const filledDetails = computed(() => {
    return details.value
        .map(d => ({ label: d.label.trim(), value: d.value.trim() }))
        .filter(d => d.label !== '');
});

function showDetailError(detail) {
    return submitted.value && detail.label.trim() === '' && detail.value.trim() !== '';
}

// The server accepts at most MAX_DETAILS per job
const atDetailLimit = computed(() => {
    return details.value.length >= MAX_DETAILS;
});

function addDetail(label = '', value = '', sourceId = null) {
    if (atDetailLimit.value) {
        return;
    }
    details.value.push({ key: nextDetailKey++, label, value, sourceId });
}

function removeDetail(detail) {
    details.value = details.value.filter(d => d.key !== detail.key);
}

function isSelected(card) {
    return details.value.some(d => d.sourceId === card.id);
}

// Clicking a saved card adds it to the entry; clicking it again takes it off. Several can be selected.
function toggleSavedDetail(card) {
    const existing = details.value.find(d => d.sourceId === card.id);
    if (existing) {
        removeDetail(existing);
    }
    else {
        addDetail(card.label, card.value, card.id);
    }
}

function deleteSavedDetail(card) {
    run(async () => {
        await api.deleteSavedDetail(card.id);
        savedDetails.value = savedDetails.value.filter(c => c.id !== card.id);
        for (const d of details.value) {
            if (d.sourceId === card.id) {
                d.sourceId = null; // keep it on the entry, it just isn't linked to a card any more
            }
        }
    }, t('entry.errDeleteDetail'));
}

// Every detail used on a saved entry becomes a reusable card (the server skips duplicates)
async function saveDetailCards(used) {
    for (const detail of used) {
        const card = await api.addSavedDetail(detail);
        if (!savedDetails.value.some(c => c.id === card.id)) {
            savedDetails.value.push(card);
        }
    }
}

const fieldErrors = computed(() => {
    const errors = {};
    if (!editing && companyId.value === null) {
        errors.company = t('entry.companyMissing');
    }
    if (taskName.value.trim() === '') {
        errors.taskName = t('common.required');
    }
    if (completionDate.value === '') {
        errors.completionDate = t('common.required');
    }
    if (setPrice.value === null) {
        errors.price = t('entry.priceMissing');
    }
    if (!(qty.value > 0)) {
        errors.quantity = t('entry.quantityMin');
    }
    else if (qty.value > MAX_QUANTITY) {
        errors.quantity = t('entry.quantityMax', { max: formatAmount(MAX_QUANTITY) });
    }
    if (details.value.some(d => d.label.trim() === '' && d.value.trim() !== '')) {
        errors.details = t('entry.needsLabel');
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
    }, t('entry.errQuickPrice'));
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
    }, t('entry.errRemoveQuickPrice'));
}

function saveJob() {
    submitted.value = true;
    successMessage.value = '';
    if (Object.keys(fieldErrors.value).length > 0) {
        return;
    }
    const data = {
        task_name: taskName.value.trim(),
        completion_date: completionDate.value,
        unit_price: setPrice.value.amount,
        currency: setPrice.value.currency,
        quantity: qty.value,
        details: filledDetails.value,
    };
    if (!editing) {
        data.company_id = companyId.value;
    }
    saving.value = true;
    if (editing) {
        saveEdit(data);
        return;
    }
    run(async () => {
        let job;
        try {
            job = await api.createJob(data);
        }
        catch (e) {
            if (e.status === 403) {
                // No longer working for that company (left or removed meanwhile)
                error.value = t('entry.notMember');
                return;
            }
            throw e;
        }
        jobs.value.unshift(job);
        successMessage.value = t('entry.saved', { name: job.task_name });
        try {
            await saveDetailCards(job.details);
        }
        catch (e) {
            // The entry itself is saved; only the reusable cards failed
            console.error(e);
        }

        // Clear the form for the next entry (currency is kept)
        taskName.value = '';
        priceInput.value = '';
        setPrice.value = null;
        quantity.value = 1;
        details.value = [];
        submitted.value = false;
    }, t('entry.errSave')).finally(() => {
        saving.value = false;
    });
}

function saveEdit(data) {
    run(async () => {
        let job;
        try {
            job = await api.updateJob(props.job.id, data);
        }
        catch (e) {
            if (e.status === 409) {
                // Marked as paid while the form was open: paid entries can't be changed
                error.value = t('entry.paidMeanwhile');
                emit('cancel');
                return;
            }
            throw e;
        }
        jobs.value = jobs.value.map(j => (j.id === job.id ? job : j));
        successMessage.value = t('entry.updated', { name: job.task_name });
        try {
            await saveDetailCards(job.details);
        }
        catch (e) {
            console.error(e);
        }
        emit('saved');
    }, t('entry.errUpdate')).finally(() => {
        saving.value = false;
    });
}
</script>
