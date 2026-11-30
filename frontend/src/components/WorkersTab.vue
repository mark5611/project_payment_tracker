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
        <p class="text-body-secondary" v-if="!workers.length">No workers yet.</p>
        <ul class="list-group" v-else>
            <li class="list-group-item d-flex flex-wrap justify-content-between align-items-center gap-2" v-for="worker in workers" :key="worker.id">
                <div>
                    <div class="fw-semibold">{{ worker.username }}</div>
                    <small class="text-body-secondary">{{ worker.email || 'No email' }}</small>
                </div>
                <div class="d-flex align-items-center gap-2">
                    <span class="badge text-bg-warning" v-if="unpaidOf(worker.id).length">
                        {{ unpaidOf(worker.id).length }} unpaid · {{ formatTotals(unpaidOf(worker.id)) }}
                    </span>
                    <span class="badge text-bg-secondary" v-else>Nothing unpaid</span>
                </div>
            </li>
        </ul>
    </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue';
import { api } from '../api.js';
import { currentUser, formatTotals, jobs, run, successMessage, workers } from '../store.js';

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
    if (email.value.trim() !== '' && !/^[^\s@]+@[^\s@]+$/.test(email.value.trim())) {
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
</script>
