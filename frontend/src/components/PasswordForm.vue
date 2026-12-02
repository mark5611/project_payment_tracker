<template>
    <form novalidate @submit.prevent="save">
        <div class="alert alert-danger" role="alert" v-if="serverError">{{ serverError }}</div>
        <!-- Lets password managers save the new password for the right account -->
        <input type="text" class="d-none" autocomplete="username" :value="currentUser.username" readonly>

        <div class="mb-3" v-if="hasPassword">
            <label for="currentPassword" class="form-label">{{ $t('password.current') }} <span class="text-danger">*</span></label>
            <input
                type="password"
                id="currentPassword"
                class="form-control"
                :class="{ 'is-invalid': showError('current') }"
                autocomplete="current-password"
                :maxlength="PASSWORD_MAX"
                v-model="current"
                ref="firstEl"
            >
            <ul class="invalid-feedback mb-0" v-if="showError('current')">
                <li>{{ fieldErrors.current }}</li>
            </ul>
        </div>

        <div class="mb-3">
            <label for="newPassword" class="form-label">{{ $t('password.new') }} <span class="text-danger">*</span></label>
            <input
                type="password"
                id="newPassword"
                class="form-control"
                :class="{ 'is-invalid': showError('next') }"
                autocomplete="new-password"
                :maxlength="PASSWORD_MAX"
                v-model="next"
                ref="newEl"
            >
            <div class="form-text" v-if="!showError('next')">{{ $t('password.minHint', { n: PASSWORD_MIN }) }}</div>
            <ul class="invalid-feedback mb-0" v-if="showError('next')">
                <li>{{ fieldErrors.next }}</li>
            </ul>
        </div>

        <div class="mb-2">
            <label for="repeatPassword" class="form-label">{{ $t('password.repeat') }} <span class="text-danger">*</span></label>
            <input
                type="password"
                id="repeatPassword"
                class="form-control"
                :class="{ 'is-invalid': showError('repeat') }"
                autocomplete="new-password"
                :maxlength="PASSWORD_MAX"
                v-model="repeat"
            >
            <ul class="invalid-feedback mb-0" v-if="showError('repeat')">
                <li>{{ fieldErrors.repeat }}</li>
            </ul>
        </div>
        <p class="small text-body-secondary mb-3">{{ $t('password.otherDevices') }}</p>

        <div class="d-flex gap-2">
            <button type="submit" class="btn btn-primary btn-sm" :disabled="busy">
                <span class="spinner-border spinner-border-sm me-2" v-if="busy"></span>
                {{ $t('common.save') }}
            </button>
            <button type="button" class="btn btn-outline-secondary btn-sm" :disabled="busy" @click="emit('cancel')">{{ $t('common.cancel') }}</button>
        </div>
    </form>
</template>

<script setup>
// Sets or changes the signed-in user's own password (shown inside the My account panel)
import { computed, onMounted, ref, watch } from 'vue';
import { t } from '../i18n.js';
import { PASSWORD_MAX, PASSWORD_MIN, changePassword, currentUser } from '../store.js';

const emit = defineEmits(['saved', 'cancel']);

// Remembered when the form opens, so it doesn't change while saving
const hasPassword = currentUser.value.has_password;

const current = ref('');
const next = ref('');
const repeat = ref('');
const submitted = ref(false);
const busy = ref(false);
const serverError = ref('');
const wrongCurrent = ref(false);
const firstEl = ref(null);
const newEl = ref(null);

const fieldErrors = computed(() => {
    const errors = {};
    if (hasPassword && current.value === '') {
        errors.current = t('common.required');
    }
    else if (wrongCurrent.value) {
        errors.current = t('password.wrongCurrent');
    }
    if (next.value === '') {
        errors.next = t('common.required');
    }
    else if (next.value.length < PASSWORD_MIN) {
        errors.next = t('password.tooShort', { n: PASSWORD_MIN });
    }
    if (repeat.value !== next.value) {
        errors.repeat = t('password.mismatch');
    }
    return errors;
});

watch(current, () => {
    wrongCurrent.value = false;
});

function showError(field) {
    return submitted.value && fieldErrors.value[field] !== undefined;
}

async function save() {
    serverError.value = '';
    submitted.value = true;
    if (Object.keys(fieldErrors.value).length > 0) {
        return;
    }
    busy.value = true;
    try {
        await changePassword(hasPassword ? current.value : null, next.value);
        emit('saved', hasPassword ? t('password.changed') : t('password.saved'));
    }
    catch (e) {
        if (e.status === 403) {
            wrongCurrent.value = true;
        }
        else if (e.status === 429) {
            serverError.value = t('login.tooManyAttempts');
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

onMounted(() => {
    (firstEl.value ?? newEl.value)?.focus();
});
</script>
