<template>
    <div class="mx-auto" style="max-width: 480px;">
        <h1 class="brand mb-4">
            <img src="/settled-logo.svg" alt="" width="40" height="40">
            <span>Settled</span>
        </h1>

        <ul class="nav nav-tabs mb-4">
            <li class="nav-item">
                <button type="button" class="nav-link" :class="{ active: mode === 'login' || mode === 'forgot' }" @click="switchMode('login')">{{ $t('login.logIn') }}</button>
            </li>
            <li class="nav-item">
                <button type="button" class="nav-link" :class="{ active: mode === 'worker' }" @click="switchMode('worker')">{{ $t('login.registerWorker') }}</button>
            </li>
            <li class="nav-item">
                <button type="button" class="nav-link" :class="{ active: mode === 'company' }" @click="switchMode('company')">{{ $t('login.createCompany') }}</button>
            </li>
        </ul>

        <div class="alert alert-danger" role="alert" v-if="serverError">{{ serverError }}</div>
        <div class="alert alert-success" role="status" v-if="forgotSent">{{ $t('login.forgotSent') }}</div>
        <p class="text-body-secondary" v-if="mode === 'worker'">{{ $t('login.workerHint') }}</p>
        <p class="text-body-secondary" v-if="mode === 'company'">{{ $t('login.createHint') }}</p>
        <p class="text-body-secondary" v-if="mode === 'forgot'">{{ $t('login.forgotHint') }}</p>

        <form novalidate @submit.prevent="submit">
            <div class="mb-3" v-if="mode === 'company'">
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
                <div class="form-text" v-else-if="registering">{{ $t('login.usernameHint') }}</div>
            </div>

            <div class="mb-3" v-if="mode !== 'forgot'">
                <label for="password" class="form-label">{{ $t('password.password') }} <span class="text-danger">*</span></label>
                <input
                    type="password"
                    id="password"
                    class="form-control"
                    :class="{ 'is-invalid': showError('password') }"
                    :autocomplete="mode === 'login' ? 'current-password' : 'new-password'"
                    :maxlength="PASSWORD_MAX"
                    v-model="password"
                >
                <div class="form-text" v-if="registering && !showError('password')">{{ $t('password.minHint', { n: PASSWORD_MIN }) }}</div>
                <ul class="invalid-feedback mb-0" v-if="showError('password')">
                    <li>{{ fieldErrors.password }}</li>
                </ul>
            </div>

            <div class="mb-3" v-if="registering">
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
                <div class="form-text" v-else>{{ $t('login.emailHint') }}</div>
            </div>

            <div class="d-flex flex-wrap align-items-center gap-3">
                <button type="submit" class="btn btn-primary btn-lg" :disabled="busy">
                    <span class="spinner-border spinner-border-sm me-2" v-if="busy"></span>
                    {{ $t(SUBMIT_LABELS[mode]) }}
                </button>
                <button type="button" class="btn btn-link p-0" v-if="mode === 'login'" @click="switchMode('forgot')">{{ $t('login.forgot') }}</button>
                <button type="button" class="btn btn-link p-0" v-if="mode === 'forgot'" @click="switchMode('login')">{{ $t('login.backToLogin') }}</button>
            </div>
        </form>
    </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue';
import { api } from '../api.js';
import { t } from '../i18n.js';
import { PASSWORD_MAX, PASSWORD_MIN, login, registerCompany, registerWorker } from '../store.js';

const SUBMIT_LABELS = {
    login: 'login.logIn',
    worker: 'login.registerWorker',
    company: 'login.createCompany',
    forgot: 'login.sendLink',
};

const mode = ref('login'); // 'login', 'worker' (sign up as a worker), 'company' (create a company) or 'forgot'
const companyName = ref('');
const username = ref('');
const email = ref('');
const password = ref('');

const submitted = ref(false);
const busy = ref(false);
const serverError = ref('');
const forgotSent = ref(false);
// Errors the server reported for a field, e.g. a username that is already taken
const serverFieldErrors = ref({});

const registering = computed(() => {
    return mode.value === 'worker' || mode.value === 'company';
});

const fieldErrors = computed(() => {
    const errors = {};
    for (const [field, key] of Object.entries(serverFieldErrors.value)) {
        errors[field] = t(key, { n: PASSWORD_MIN });
    }
    if (mode.value === 'company' && companyName.value.trim() === '') {
        errors.companyName = t('common.required');
    }
    if (username.value.trim() === '') {
        errors.username = t('common.required');
    }
    if (mode.value !== 'forgot') {
        if (password.value === '') {
            errors.password = t('common.required');
        }
        else if (registering.value && password.value.length < PASSWORD_MIN) {
            errors.password = t('password.tooShort', { n: PASSWORD_MIN });
        }
    }
    if (registering.value && email.value.trim() !== '' && !/^[^\s@]+@[^\s@]+$/.test(email.value.trim())) {
        errors.email = t('common.invalidEmail');
    }
    return errors;
});

// Editing a field clears the server's message about it
watch(companyName, () => {
    if (serverFieldErrors.value.companyName) {
        serverFieldErrors.value = {};
    }
});

watch(username, () => {
    if (serverFieldErrors.value.username) {
        serverFieldErrors.value = {};
    }
});

watch(password, () => {
    if (serverFieldErrors.value.password) {
        serverFieldErrors.value = {};
    }
});

function showError(field) {
    return submitted.value && fieldErrors.value[field] !== undefined;
}

function switchMode(value) {
    mode.value = value;
    password.value = '';
    submitted.value = false;
    serverError.value = '';
    serverFieldErrors.value = {};
    forgotSent.value = false;
}

async function send() {
    const name = username.value.trim();
    if (mode.value === 'login') {
        await login(name, password.value);
    }
    else if (mode.value === 'worker') {
        await registerWorker(name, email.value.trim(), password.value);
    }
    else if (mode.value === 'company') {
        await registerCompany(companyName.value.trim(), name, email.value.trim(), password.value);
    }
    else {
        await api.forgotPassword(name);
        forgotSent.value = true;
    }
}

async function submit() {
    serverError.value = '';
    serverFieldErrors.value = {};
    forgotSent.value = false;
    submitted.value = true;
    if (Object.keys(fieldErrors.value).length > 0) {
        return;
    }

    busy.value = true;
    try {
        await send();
    }
    catch (e) {
        if (e.status === 401) {
            serverError.value = t('login.wrongLogin');
        }
        else if (e.status === 400 && e.detail === 'new_password_too_short') {
            // An account from before passwords: what they type becomes their password
            serverFieldErrors.value = { password: 'login.choosePassword' };
        }
        else if (e.status === 403) {
            serverError.value = t('login.removed');
        }
        else if (e.status === 429) {
            serverError.value = t('login.tooManyAttempts');
        }
        else if (e.status === 409 && e.detail === 'username_taken') {
            serverFieldErrors.value = { username: 'login.usernameTaken' };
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
