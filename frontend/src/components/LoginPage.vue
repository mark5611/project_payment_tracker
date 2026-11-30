<template>
    <div class="mx-auto" style="max-width: 480px;">
        <h1 class="h3 mb-4 text-center">PaymentTracker</h1>

        <ul class="nav nav-tabs mb-4">
            <li class="nav-item">
                <button type="button" class="nav-link" :class="{ active: mode === 'login' }" @click="switchMode('login')">{{ $t('login.logIn') }}</button>
            </li>
            <li class="nav-item">
                <button type="button" class="nav-link" :class="{ active: mode === 'register' }" @click="switchMode('register')">{{ $t('login.createCompany') }}</button>
            </li>
        </ul>

        <div class="alert alert-danger" role="alert" v-if="serverError">{{ serverError }}</div>
        <p class="text-body-secondary" v-if="mode === 'register'">
            {{ $t('login.createHint') }}
        </p>

        <form novalidate @submit.prevent="submit">
            <div class="mb-3">
                <label for="companyName" class="form-label">{{ $t('login.companyName') }} <span class="text-danger">*</span></label>
                <input
                    type="text"
                    id="companyName"
                    class="form-control"
                    :class="{ 'is-invalid': showError('companyName') }"
                    autocomplete="organization"
                    maxlength="100"
                    v-model="companyName"
                >
                <ul class="invalid-feedback mb-0" v-if="showError('companyName')">
                    <li>{{ fieldErrors.companyName }}</li>
                </ul>
            </div>

            <div class="mb-3">
                <label for="username" class="form-label">{{ $t('common.username') }} <span class="text-danger">*</span></label>
                <input
                    type="text"
                    id="username"
                    class="form-control"
                    :class="{ 'is-invalid': showError('username') }"
                    autocomplete="username"
                    maxlength="50"
                    v-model="username"
                >
                <ul class="invalid-feedback mb-0" v-if="showError('username')">
                    <li>{{ fieldErrors.username }}</li>
                </ul>
            </div>

            <div class="mb-3" v-if="mode === 'register'">
                <label for="email" class="form-label">{{ $t('common.email') }}</label>
                <input
                    type="email"
                    id="email"
                    class="form-control"
                    :class="{ 'is-invalid': showError('email') }"
                    autocomplete="email"
                    maxlength="254"
                    v-model="email"
                >
                <ul class="invalid-feedback mb-0" v-if="showError('email')">
                    <li>{{ fieldErrors.email }}</li>
                </ul>
            </div>

            <button type="submit" class="btn btn-primary btn-lg" :disabled="busy">
                <span class="spinner-border spinner-border-sm me-2" v-if="busy"></span>
                {{ mode === 'login' ? $t('login.logIn') : $t('login.createCompany') }}
            </button>
        </form>
    </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue';
import { t } from '../i18n.js';
import { login, registerCompany } from '../store.js';

const mode = ref('login'); // 'login' or 'register'
const companyName = ref('');
const username = ref('');
const email = ref('');

const submitted = ref(false);
const busy = ref(false);
const serverError = ref('');
// Errors the server reported for a field, e.g. a company name that is already taken
const serverFieldErrors = ref({});

const fieldErrors = computed(() => {
    const errors = {};
    for (const [field, key] of Object.entries(serverFieldErrors.value)) {
        errors[field] = t(key);
    }
    if (companyName.value.trim() === '') {
        errors.companyName = t('common.required');
    }
    if (username.value.trim() === '') {
        errors.username = t('common.required');
    }
    if (mode.value === 'register' && email.value.trim() !== '' && !/^[^\s@]+@[^\s@]+$/.test(email.value.trim())) {
        errors.email = t('common.invalidEmail');
    }
    return errors;
});

// Editing the company name clears a "name already exists" message
watch(companyName, () => {
    if (serverFieldErrors.value.companyName) {
        serverFieldErrors.value = {};
    }
});

function showError(field) {
    return submitted.value && fieldErrors.value[field] !== undefined;
}

function switchMode(value) {
    mode.value = value;
    submitted.value = false;
    serverError.value = '';
    serverFieldErrors.value = {};
}

async function submit() {
    serverError.value = '';
    serverFieldErrors.value = {};
    submitted.value = true;
    if (Object.keys(fieldErrors.value).length > 0) {
        return;
    }

    busy.value = true;
    try {
        if (mode.value === 'login') {
            await login(companyName.value.trim(), username.value.trim());
        }
        else {
            await registerCompany(companyName.value.trim(), username.value.trim(), email.value.trim());
        }
    }
    catch (e) {
        if (e.status === 401) {
            serverError.value = t('login.notFound');
        }
        else if (e.status === 403) {
            serverError.value = t('login.removed');
        }
        else if (e.status === 409) {
            serverFieldErrors.value = { companyName: 'login.companyTaken' };
        }
        else {
            console.error(e);
            serverError.value = t('login.failed');
        }
    }
    finally {
        busy.value = false;
    }
}
</script>
