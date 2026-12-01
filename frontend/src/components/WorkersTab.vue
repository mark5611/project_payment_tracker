<template>
    <div>
        <form class="card mb-4" novalidate @submit.prevent="addWorker">
            <div class="card-header">{{ $t('workers.add') }}</div>
            <div class="card-body">
                <div class="row g-3">
                    <div class="col-md-6">
                        <label for="workerUsername" class="form-label">{{ $t('common.username') }} <span class="text-danger">*</span></label>
                        <input
                            type="text"
                            id="workerUsername"
                            class="form-control"
                            :class="{ 'is-invalid': showError('username') }"
                            maxlength="50"
                            v-model="username"
                        >
                        <ul class="invalid-feedback mb-0" v-if="showError('username')">
                            <li>{{ fieldErrors.username }}</li>
                        </ul>
                    </div>
                    <div class="col-md-6">
                        <label for="workerEmail" class="form-label">{{ $t('common.email') }}</label>
                        <input
                            type="email"
                            id="workerEmail"
                            class="form-control"
                            :class="{ 'is-invalid': showError('email') }"
                            maxlength="254"
                            v-model="email"
                        >
                        <ul class="invalid-feedback mb-0" v-if="showError('email')">
                            <li>{{ fieldErrors.email }}</li>
                        </ul>
                    </div>
                    <div class="col-md-6">
                        <label for="workerPassword" class="form-label">{{ $t('password.password') }} <span class="text-danger">*</span></label>
                        <input
                            type="password"
                            id="workerPassword"
                            class="form-control"
                            :class="{ 'is-invalid': showError('password') }"
                            autocomplete="new-password"
                            :maxlength="PASSWORD_MAX"
                            v-model="password"
                        >
                        <div class="form-text" v-if="!showError('password')">{{ $t('workers.passwordHint', { n: PASSWORD_MIN }) }}</div>
                        <ul class="invalid-feedback mb-0" v-if="showError('password')">
                            <li>{{ fieldErrors.password }}</li>
                        </ul>
                    </div>
                </div>
                <button type="submit" class="btn btn-primary mt-3" :disabled="busy">
                    <span class="spinner-border spinner-border-sm me-2" v-if="busy"></span>
                    {{ $t('workers.add') }}
                </button>
                <p class="small text-body-secondary mt-3 mb-0">
                    <i18n-t keypath="workers.loginHint" tag="span" scope="global">
                        <template #company><strong>{{ currentUser.company_name }}</strong></template>
                    </i18n-t>
                </p>
            </div>
        </form>

        <h2 class="h6 text-body-secondary mb-2">{{ $t('workers.list') }}</h2>
        <p class="text-body-secondary" v-if="!activeWorkers.length">{{ $t('workers.none') }}</p>
        <ul class="list-group mb-4" v-else>
            <li class="list-group-item" v-for="worker in activeWorkers" :key="worker.id">
                <!-- Editing -->
                <form class="row g-2 align-items-start" novalidate v-if="editingId === worker.id" @submit.prevent="saveEdit(worker)">
                    <div class="col-md-4">
                        <label :for="`editName${worker.id}`" class="form-label small mb-1">{{ $t('common.username') }} <span class="text-danger">*</span></label>
                        <input
                            type="text"
                            :id="`editName${worker.id}`"
                            class="form-control"
                            :class="{ 'is-invalid': showEditError('username') }"
                            maxlength="50"
                            v-model="editName"
                        >
                        <ul class="invalid-feedback mb-0" v-if="showEditError('username')">
                            <li>{{ editErrors.username }}</li>
                        </ul>
                    </div>
                    <div class="col-md-4">
                        <label :for="`editEmail${worker.id}`" class="form-label small mb-1">{{ $t('common.email') }}</label>
                        <input
                            type="email"
                            :id="`editEmail${worker.id}`"
                            class="form-control"
                            :class="{ 'is-invalid': showEditError('email') }"
                            maxlength="254"
                            v-model="editEmail"
                        >
                        <ul class="invalid-feedback mb-0" v-if="showEditError('email')">
                            <li>{{ editErrors.email }}</li>
                        </ul>
                    </div>
                    <div class="col-md-4">
                        <label :for="`editPassword${worker.id}`" class="form-label small mb-1">{{ $t('workers.newPassword') }}</label>
                        <input
                            type="password"
                            :id="`editPassword${worker.id}`"
                            class="form-control"
                            :class="{ 'is-invalid': showEditError('password') }"
                            autocomplete="new-password"
                            :maxlength="PASSWORD_MAX"
                            :placeholder="$t('workers.keepPassword')"
                            v-model="editPassword"
                        >
                        <ul class="invalid-feedback mb-0" v-if="showEditError('password')">
                            <li>{{ editErrors.password }}</li>
                        </ul>
                        <div class="form-text" v-else-if="editPassword">{{ $t('workers.newPasswordHint') }}</div>
                    </div>
                    <div class="col-12 d-flex gap-2">
                        <button type="submit" class="btn btn-primary btn-sm" :disabled="busy">{{ $t('common.save') }}</button>
                        <button type="button" class="btn btn-outline-secondary btn-sm" :disabled="busy" @click="cancelEdit">{{ $t('common.cancel') }}</button>
                    </div>
                </form>

                <!-- Viewing -->
                <div class="d-flex flex-wrap justify-content-between align-items-center gap-2" v-else>
                    <div>
                        <div class="fw-semibold">{{ worker.username }}</div>
                        <small class="text-body-secondary">{{ worker.email || $t('common.noEmail') }}</small>
                    </div>
                    <div class="d-flex flex-wrap align-items-center gap-2">
                        <span class="badge text-bg-danger" v-if="!worker.has_password" :title="$t('workers.noPasswordHint')">{{ $t('workers.noPassword') }}</span>
                        <span class="badge text-bg-warning" v-if="unpaidOf(worker.id).length">
                            {{ $t('workers.unpaid', { n: unpaidOf(worker.id).length, total: formatTotals(unpaidOf(worker.id)) }) }}
                        </span>
                        <span class="badge text-bg-secondary" v-else>{{ $t('workers.nothingUnpaid') }}</span>
                        <button type="button" class="btn btn-sm btn-outline-secondary" :disabled="busy" @click="startEdit(worker)">{{ $t('workers.edit') }}</button>
                        <ConfirmButton
                            button-class="btn btn-sm btn-outline-danger"
                            :title="$t('workers.removeHint')"
                            :disabled="busy"
                            @confirm="removeWorker(worker)"
                        >
                            {{ $t('workers.remove') }}
                        </ConfirmButton>
                    </div>
                </div>
            </li>
        </ul>

        <template v-if="removedWorkers.length">
            <h2 class="h6 text-body-secondary mb-1">{{ $t('workers.removedTitle') }}</h2>
            <p class="small text-body-secondary mb-2">{{ $t('workers.removedHint') }}</p>
            <ul class="list-group">
                <li class="list-group-item d-flex flex-wrap justify-content-between align-items-center gap-2" v-for="worker in removedWorkers" :key="worker.id">
                    <div>
                        <div class="fw-semibold text-body-secondary">{{ worker.username }}</div>
                        <small class="text-body-secondary">{{ worker.email || $t('common.noEmail') }}</small>
                    </div>
                    <div class="d-flex flex-wrap align-items-center gap-2">
                        <span class="badge text-bg-warning" v-if="unpaidOf(worker.id).length">
                            {{ $t('workers.unpaid', { n: unpaidOf(worker.id).length, total: formatTotals(unpaidOf(worker.id)) }) }}
                        </span>
                        <button type="button" class="btn btn-sm btn-outline-secondary" :disabled="busy" @click="restoreWorker(worker)">{{ $t('workers.restore') }}</button>
                    </div>
                </li>
            </ul>
        </template>
    </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue';
import { api } from '../api.js';
import { t } from '../i18n.js';
import { PASSWORD_MAX, PASSWORD_MIN, currentUser, formatTotals, jobs, run, successMessage, workers } from '../store.js';
import ConfirmButton from './ConfirmButton.vue';

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+$/;

const username = ref('');
const email = ref('');
const password = ref('');
const submitted = ref(false);
const busy = ref(false);
const takenName = ref(''); // username the server said is already used

const fieldErrors = computed(() => {
    const errors = {};
    const name = username.value.trim();
    if (name === '') {
        errors.username = t('common.required');
    }
    else if (takenName.value && name.toLowerCase() === takenName.value.toLowerCase()) {
        errors.username = t('common.usernameTaken');
    }
    if (email.value.trim() !== '' && !EMAIL_PATTERN.test(email.value.trim())) {
        errors.email = t('common.invalidEmail');
    }
    if (password.value === '') {
        errors.password = t('common.required');
    }
    else if (password.value.length < PASSWORD_MIN) {
        errors.password = t('password.tooShort', { n: PASSWORD_MIN });
    }
    return errors;
});

watch(username, () => {
    takenName.value = '';
});

function showError(field) {
    return submitted.value && fieldErrors.value[field] !== undefined;
}

function unpaidOf(workerId) {
    return jobs.value.filter(job => job.worker_id === workerId && job.payment_id === null);
}

async function addWorker() {
    submitted.value = true;
    successMessage.value = '';
    if (Object.keys(fieldErrors.value).length > 0) {
        return;
    }
    busy.value = true;
    const name = username.value.trim();
    await run(async () => {
        try {
            const worker = await api.createWorker({ username: name, email: email.value.trim() || null, password: password.value });
            workers.value = [...workers.value, worker].sort((a, b) => a.username.localeCompare(b.username));
            successMessage.value = t('workers.added', { name: worker.username });
            username.value = '';
            email.value = '';
            password.value = '';
            submitted.value = false;
        }
        catch (e) {
            if (e.status === 409) {
                takenName.value = name; // shown under the field instead of as an alert
                return;
            }
            throw e;
        }
    }, t('workers.errAdd'));
    busy.value = false;
}

// ---------- Listing ----------

function byName(a, b) {
    return a.username.localeCompare(b.username);
}

const activeWorkers = computed(() => {
    return workers.value.filter(w => w.active).sort(byName);
});

const removedWorkers = computed(() => {
    return workers.value.filter(w => !w.active).sort(byName);
});

// Replace one worker in the shared list (and keep their name on their jobs in step)
function replaceWorker(updated) {
    workers.value = workers.value.map(w => (w.id === updated.id ? updated : w));
    for (const job of jobs.value) {
        if (job.worker_id === updated.id) {
            job.worker_name = updated.username;
        }
    }
}

// ---------- Editing ----------

const editingId = ref(null);
const editName = ref('');
const editEmail = ref('');
const editPassword = ref(''); // empty = keep the current password
const editSubmitted = ref(false);
const editTakenName = ref('');

const editErrors = computed(() => {
    const errors = {};
    const name = editName.value.trim();
    if (name === '') {
        errors.username = t('common.required');
    }
    else if (editTakenName.value && name.toLowerCase() === editTakenName.value.toLowerCase()) {
        errors.username = t('common.usernameTaken');
    }
    if (editEmail.value.trim() !== '' && !EMAIL_PATTERN.test(editEmail.value.trim())) {
        errors.email = t('common.invalidEmail');
    }
    if (editPassword.value !== '' && editPassword.value.length < PASSWORD_MIN) {
        errors.password = t('password.tooShort', { n: PASSWORD_MIN });
    }
    return errors;
});

watch(editName, () => {
    editTakenName.value = '';
});

function showEditError(field) {
    return editSubmitted.value && editErrors.value[field] !== undefined;
}

function startEdit(worker) {
    editingId.value = worker.id;
    editName.value = worker.username;
    editEmail.value = worker.email ?? '';
    editPassword.value = '';
    editSubmitted.value = false;
    editTakenName.value = '';
    successMessage.value = '';
}

function cancelEdit() {
    editingId.value = null;
}

async function saveEdit(worker) {
    editSubmitted.value = true;
    if (Object.keys(editErrors.value).length > 0) {
        return;
    }
    busy.value = true;
    const name = editName.value.trim();
    await run(async () => {
        try {
            let updated = await api.updateWorker(worker.id, { username: name, email: editEmail.value.trim() || null });
            if (editPassword.value !== '') {
                updated = await api.setWorkerPassword(worker.id, editPassword.value);
            }
            replaceWorker(updated);
            editPassword.value = '';
            editingId.value = null;
            successMessage.value = t('workers.updated', { name: updated.username });
        }
        catch (e) {
            if (e.status === 409) {
                editTakenName.value = name;
                return;
            }
            throw e;
        }
    }, t('workers.errUpdate'));
    busy.value = false;
}

// ---------- Removing and restoring ----------

async function removeWorker(worker) {
    busy.value = true;
    successMessage.value = '';
    await run(async () => {
        replaceWorker(await api.removeWorker(worker.id));
        successMessage.value = t('workers.removedMessage', { name: worker.username });
    }, t('workers.errRemove'));
    busy.value = false;
}

async function restoreWorker(worker) {
    busy.value = true;
    successMessage.value = '';
    await run(async () => {
        replaceWorker(await api.restoreWorker(worker.id));
        successMessage.value = t('workers.restoredMessage', { name: worker.username });
    }, t('workers.errRestore'));
    busy.value = false;
}
</script>

