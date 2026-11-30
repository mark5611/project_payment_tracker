<template>
    <div>
        <form class="card mb-4" novalidate @submit.prevent="addWorker">
            <div class="card-header">Add Worker</div>
            <div class="card-body">
                <div class="row g-3">
                    <div class="col-md-6">
                        <label for="workerUsername" class="form-label">Username <span class="text-danger">*</span></label>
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
                        <label for="workerEmail" class="form-label">Email</label>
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
                </div>
                <button type="submit" class="btn btn-primary mt-3" :disabled="busy">
                    <span class="spinner-border spinner-border-sm me-2" v-if="busy"></span>
                    Add Worker
                </button>
                <p class="small text-body-secondary mt-3 mb-0">
                    Workers log in with the company name <strong>{{ currentUser.company_name }}</strong> and their username.
                </p>
            </div>
        </form>

        <h2 class="h6 text-body-secondary mb-2">Workers</h2>
        <p class="text-body-secondary" v-if="!activeWorkers.length">No workers yet.</p>
        <ul class="list-group mb-4" v-else>
            <li class="list-group-item" v-for="worker in activeWorkers" :key="worker.id">
                <!-- Editing -->
                <form class="row g-2 align-items-start" novalidate v-if="editingId === worker.id" @submit.prevent="saveEdit(worker)">
                    <div class="col-md-5">
                        <label :for="`editName${worker.id}`" class="form-label small mb-1">Username <span class="text-danger">*</span></label>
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
                    <div class="col-md-5">
                        <label :for="`editEmail${worker.id}`" class="form-label small mb-1">Email</label>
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
                    <div class="col-md-2 d-flex gap-2 edit-actions">
                        <button type="submit" class="btn btn-primary btn-sm" :disabled="busy">Save</button>
                        <button type="button" class="btn btn-outline-secondary btn-sm" :disabled="busy" @click="cancelEdit">Cancel</button>
                    </div>
                </form>

                <!-- Viewing -->
                <div class="d-flex flex-wrap justify-content-between align-items-center gap-2" v-else>
                    <div>
                        <div class="fw-semibold">{{ worker.username }}</div>
                        <small class="text-body-secondary">{{ worker.email || 'No email' }}</small>
                    </div>
                    <div class="d-flex flex-wrap align-items-center gap-2">
                        <span class="badge text-bg-warning" v-if="unpaidOf(worker.id).length">
                            {{ unpaidOf(worker.id).length }} unpaid · {{ formatTotals(unpaidOf(worker.id)) }}
                        </span>
                        <span class="badge text-bg-secondary" v-else>Nothing unpaid</span>
                        <button type="button" class="btn btn-sm btn-outline-secondary" :disabled="busy" @click="startEdit(worker)">Edit</button>
                        <ConfirmButton
                            button-class="btn btn-sm btn-outline-danger"
                            title="Logs the worker out and stops them logging in. Their jobs are kept."
                            :disabled="busy"
                            @confirm="removeWorker(worker)"
                        >
                            Remove
                        </ConfirmButton>
                    </div>
                </div>
            </li>
        </ul>

        <template v-if="removedWorkers.length">
            <h2 class="h6 text-body-secondary mb-1">Removed Workers</h2>
            <p class="small text-body-secondary mb-2">They can't log in. Their jobs and payments are kept, and unpaid jobs can still be paid.</p>
            <ul class="list-group">
                <li class="list-group-item d-flex flex-wrap justify-content-between align-items-center gap-2" v-for="worker in removedWorkers" :key="worker.id">
                    <div>
                        <div class="fw-semibold text-body-secondary">{{ worker.username }}</div>
                        <small class="text-body-secondary">{{ worker.email || 'No email' }}</small>
                    </div>
                    <div class="d-flex flex-wrap align-items-center gap-2">
                        <span class="badge text-bg-warning" v-if="unpaidOf(worker.id).length">
                            {{ unpaidOf(worker.id).length }} unpaid · {{ formatTotals(unpaidOf(worker.id)) }}
                        </span>
                        <button type="button" class="btn btn-sm btn-outline-secondary" :disabled="busy" @click="restoreWorker(worker)">Restore</button>
                    </div>
                </li>
            </ul>
        </template>
    </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue';
import { api } from '../api.js';
import { currentUser, formatTotals, jobs, run, successMessage, workers } from '../store.js';
import ConfirmButton from './ConfirmButton.vue';

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+$/;

const username = ref('');
const email = ref('');
const submitted = ref(false);
const busy = ref(false);
const takenName = ref(''); // username the server said is already used

const fieldErrors = computed(() => {
    const errors = {};
    const name = username.value.trim();
    if (name === '') {
        errors.username = 'This field is required';
    }
    else if (takenName.value && name.toLowerCase() === takenName.value.toLowerCase()) {
        errors.username = 'This username is already used in your company';
    }
    if (email.value.trim() !== '' && !EMAIL_PATTERN.test(email.value.trim())) {
        errors.email = 'Enter a valid email address, or leave it empty';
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
            const worker = await api.createWorker({ username: name, email: email.value.trim() || null });
            workers.value = [...workers.value, worker].sort((a, b) => a.username.localeCompare(b.username));
            successMessage.value = `Worker "${worker.username}" was added.`;
            username.value = '';
            email.value = '';
            submitted.value = false;
        }
        catch (e) {
            if (e.status === 409) {
                takenName.value = name; // shown under the field instead of as an alert
                return;
            }
            throw e;
        }
    }, 'Sorry, the worker could not be added. Please try again.');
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
const editSubmitted = ref(false);
const editTakenName = ref('');

const editErrors = computed(() => {
    const errors = {};
    const name = editName.value.trim();
    if (name === '') {
        errors.username = 'This field is required';
    }
    else if (editTakenName.value && name.toLowerCase() === editTakenName.value.toLowerCase()) {
        errors.username = 'This username is already used in your company';
    }
    if (editEmail.value.trim() !== '' && !EMAIL_PATTERN.test(editEmail.value.trim())) {
        errors.email = 'Enter a valid email address, or leave it empty';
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
            const updated = await api.updateWorker(worker.id, { username: name, email: editEmail.value.trim() || null });
            replaceWorker(updated);
            editingId.value = null;
            successMessage.value = `Worker "${updated.username}" was updated.`;
        }
        catch (e) {
            if (e.status === 409) {
                editTakenName.value = name;
                return;
            }
            throw e;
        }
    }, 'Sorry, the worker could not be updated. Please try again.');
    busy.value = false;
}

// ---------- Removing and restoring ----------

async function removeWorker(worker) {
    busy.value = true;
    successMessage.value = '';
    await run(async () => {
        replaceWorker(await api.removeWorker(worker.id));
        successMessage.value = `"${worker.username}" was removed and can no longer log in.`;
    }, 'Sorry, the worker could not be removed. Please try again.');
    busy.value = false;
}

async function restoreWorker(worker) {
    busy.value = true;
    successMessage.value = '';
    await run(async () => {
        replaceWorker(await api.restoreWorker(worker.id));
        successMessage.value = `"${worker.username}" was restored and can log in again.`;
    }, 'Sorry, the worker could not be restored. Please try again.');
    busy.value = false;
}
</script>

