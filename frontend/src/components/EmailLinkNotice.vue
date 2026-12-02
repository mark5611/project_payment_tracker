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
// Handles the links in emails: ?verify=… (confirm an email address) and ?unsubscribe=… (stop notifications).
// Works whether or not the user is logged in on this device.
import { onMounted, ref } from 'vue';
import { api } from '../api.js';
import { currentUser } from '../store.js';

// none, working, verified, verifyFailed, askUnsubscribe, unsubscribed, unsubscribeFailed
const state = ref('none');
const resultEmail = ref('');
let unsubscribeToken = '';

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
    if (!verifyToken && !unsubscribeToken) {
        return;
    }
    // Take the secret out of the address bar (and out of the browser history)
    window.history.replaceState(null, '', window.location.pathname);
    if (verifyToken) {
        verify(verifyToken);
    }
    else {
        state.value = 'askUnsubscribe';
    }
});
</script>
