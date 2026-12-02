<template>
    <div class="mx-auto" style="max-width: 480px;">
        <h1 class="h3 mb-4 text-center">Settled</h1>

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

            <div class="mb-3">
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
                <div class="form-text" v-if="mode === 'register' && !showError('password')">{{ $t('password.minHint', { n: PASSWORD_MIN }) }}</div>
                <ul class="invalid-feedback mb-0" v-if="showError('password')">
                    <li>{{ fieldErrors.password }}</li>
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
                <div class="form-text" v-else>{{ $t('login.emailHint') }}</div>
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
import { PASSWORD_MAX, PASSWORD_MIN, login, registerCompany } from '../store.js';

const mode = ref('login'); // 'login' or 'register'
const companyName = ref('');
const username = ref('');
const email = ref('');
const password = ref('');

const submitted = ref(false);
const busy = ref(false);
const serverError = ref('');
// Errors the server reported for a field, e.g. a company name that is already taken
const serverFieldErrors = ref({});

const fieldErrors = computed(() => {
    const errors = {};
    for (const [field, key] of Object.entries(serverFieldErrors.value)) {
        errors[field] = t(key, { n: PASSWORD_MIN });
    }
    if (companyName.value.trim() === '') {
        errors.companyName = t('common.required');
    }
    if (username.value.trim() === '') {
        errors.username = t('common.required');
    }
    if (password.value === '') {
        errors.password = t('common.required');
    }
    else if (mode.value === 'register' && password.value.length < PASSWORD_MIN) {
        errors.password = t('password.tooShort', { n: PASSWORD_MIN });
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

// Editing the password clears a "choose a longer password" message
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
            await login(companyName.value.trim(), username.value.trim(), password.value);
        }
        else {
            await registerCompany(companyName.value.trim(), username.value.trim(), email.value.trim(), password.value);
        }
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
