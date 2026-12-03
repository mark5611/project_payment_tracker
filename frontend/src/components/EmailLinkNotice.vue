<template>
    <div class="mx-auto mb-4" style="max-width: 560px;" v-if="state !== 'none'">
        <div class="alert alert-info d-flex align-items-center gap-2" role="status" v-if="state === 'working'">
            <span class="spinner-border spinner-border-sm"></span>
            {{ $t('app.loading') }}
        </div>
        <div class="alert alert-success alert-dismissible" role="status" v-else-if="state === 'verified'">
            {{ $t('links.verified', { email: resultEmail }) }}
            <button type="button" class="btn-close" :aria-label="$t('common.close')" @click="state = 'none'"></button>
        </div>
        <div class="alert alert-danger alert-dismissible" role="alert" v-else-if="state === 'verifyFailed'">
            {{ $t('links.verifyFailed') }}
            <button type="button" class="btn-close" :aria-label="$t('common.close')" @click="state = 'none'"></button>
        </div>

        <!-- Unsubscribing needs a click: mail scanners open links on their own, and that alone must not unsubscribe -->
        <div class="card" v-else-if="state === 'askUnsubscribe'">
            <div class="card-body">
                <h2 class="h6">{{ $t('links.unsubscribeTitle') }}</h2>
                <p class="text-body-secondary small">{{ $t('links.unsubscribeText') }}</p>
                <div class="d-flex gap-2">
                    <button type="button" class="btn btn-sm btn-danger" @click="unsubscribe">{{ $t('links.unsubscribe') }}</button>
                    <button type="button" class="btn btn-sm btn-outline-secondary" @click="state = 'none'">{{ $t('common.cancel') }}</button>
                </div>
            </div>
        </div>
        <!-- From a "forgot password" email -->
        <form class="card" novalidate v-else-if="state === 'reset'" @submit.prevent="saveReset">
            <div class="card-body">
                <h2 class="h6">{{ $t('links.resetTitle') }}</h2>
                <div class="alert alert-danger py-2" role="alert" v-if="resetError">{{ resetError }}</div>
                <div class="mb-3">
                    <label for="resetPassword" class="form-label">{{ $t('password.new') }}</label>
                    <input
                        type="password"
                        id="resetPassword"
                        class="form-control"
                        :class="{ 'is-invalid': resetSubmitted && resetErrors.password }"
                        autocomplete="new-password"
                        :maxlength="PASSWORD_MAX"
                        v-model="newPassword"
                    >
                    <ul class="invalid-feedback mb-0" v-if="resetSubmitted && resetErrors.password">
                        <li>{{ resetErrors.password }}</li>
                    </ul>
                    <div class="form-text" v-else>{{ $t('password.minHint', { n: PASSWORD_MIN }) }}</div>
                </div>
                <div class="mb-3">
                    <label for="resetRepeat" class="form-label">{{ $t('password.repeat') }}</label>
                    <input
                        type="password"
                        id="resetRepeat"
                        class="form-control"
                        :class="{ 'is-invalid': resetSubmitted && resetErrors.repeat }"
                        autocomplete="new-password"
                        :maxlength="PASSWORD_MAX"
                        v-model="repeatPassword"
                    >
                    <ul class="invalid-feedback mb-0" v-if="resetSubmitted && resetErrors.repeat">
                        <li>{{ resetErrors.repeat }}</li>
                    </ul>
                </div>
                <div class="d-flex gap-2">
                    <button type="submit" class="btn btn-sm btn-primary" :disabled="resetBusy">{{ $t('links.resetSave') }}</button>
                    <button type="button" class="btn btn-sm btn-outline-secondary" :disabled="resetBusy" @click="state = 'none'">{{ $t('common.cancel') }}</button>
                </div>
            </div>
        </form>
        <div class="alert alert-success alert-dismissible" role="status" v-else-if="state === 'resetDone'">
            {{ $t('links.resetDone') }}
            <button type="button" class="btn-close" :aria-label="$t('common.close')" @click="state = 'none'"></button>
        </div>
        <div class="alert alert-success alert-dismissible" role="status" v-else-if="state === 'unsubscribed'">
            {{ $t('links.unsubscribed') }}
            <button type="button" class="btn-close" :aria-label="$t('common.close')" @click="state = 'none'"></button>
        </div>
        <div class="alert alert-danger alert-dismissible" role="alert" v-else-if="state === 'unsubscribeFailed'">
            {{ $t('links.unsubscribeFailed') }}
            <button type="button" class="btn-close" :aria-label="$t('common.close')" @click="state = 'none'"></button>
        </div>
    </div>
</template>

<script setup>
// Handles the links in emails: ?verify=… (confirm an email address), ?unsubscribe=… (stop notifications)
// and ?reset=… (choose a new password). Works whether or not the user is logged in on this device.
import { computed, onMounted, ref } from 'vue';
import { api } from '../api.js';
import { t } from '../i18n.js';
import { PASSWORD_MAX, PASSWORD_MIN, currentUser, resetPassword } from '../store.js';

// none, working, verified, verifyFailed, askUnsubscribe, unsubscribed, unsubscribeFailed, reset, resetDone
const state = ref('none');
const resultEmail = ref('');
let unsubscribeToken = '';
let resetToken = '';

const newPassword = ref('');
const repeatPassword = ref('');
const resetSubmitted = ref(false);
const resetBusy = ref(false);
const resetError = ref('');

const resetErrors = computed(() => {
    const errors = {};
    if (newPassword.value.length < PASSWORD_MIN) {
        errors.password = t('password.tooShort', { n: PASSWORD_MIN });
    }
    if (repeatPassword.value !== newPassword.value) {
        errors.repeat = t('password.mismatch');
    }
    return errors;
});

async function saveReset() {
    resetSubmitted.value = true;
    resetError.value = '';
    if (Object.keys(resetErrors.value).length > 0) {
        return;
    }
    resetBusy.value = true;
    try {
        await resetPassword(resetToken, newPassword.value);
        state.value = 'resetDone';
    }
    catch (e) {
        if (e.status === 400) {
            resetError.value = t('links.resetFailed');
        }
        else if (e.status === 429) {
            resetError.value = t('login.tooManyAttempts');
        }
        else {
            console.error(e);
            resetError.value = t('login.failed');
        }
    }
    finally {
        resetBusy.value = false;
    }
}

// The account may be loading at the same time; once it's there, show the new settings
async function refreshAccount() {
    if (currentUser.value) {
        try {
            currentUser.value = await api.me();
        }
        catch (e) {
            console.error(e);
        }
    }
}

async function verify(token) {
    state.value = 'working';
    try {
        const result = await api.verifyEmail(token);
        resultEmail.value = result.email;
        state.value = 'verified';
        await refreshAccount();
    }
    catch (e) {
        console.error(e);
        state.value = 'verifyFailed';
    }
}

async function unsubscribe() {
    state.value = 'working';
    try {
        await api.unsubscribe(unsubscribeToken);
        state.value = 'unsubscribed';
        await refreshAccount();
    }
    catch (e) {
        console.error(e);
        state.value = 'unsubscribeFailed';
    }
}

onMounted(() => {
    const params = new URLSearchParams(window.location.search);
    const verifyToken = params.get('verify');
    unsubscribeToken = params.get('unsubscribe') ?? '';
    resetToken = params.get('reset') ?? '';
    if (!verifyToken && !unsubscribeToken && !resetToken) {
        return;
    }
    // Take the secret out of the address bar (and out of the browser history)
    window.history.replaceState(null, '', window.location.pathname);
    if (verifyToken) {
        verify(verifyToken);
    }
    else if (resetToken) {
        state.value = 'reset';
    }
    else {
        state.value = 'askUnsubscribe';
    }
});
</script>
