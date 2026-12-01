<template>
    <Teleport to="body">
        <div class="modal d-block" tabindex="-1" role="dialog" aria-modal="true" aria-labelledby="passwordTitle" @click.self="close">
            <div class="modal-dialog modal-dialog-centered">
                <form class="modal-content" novalidate @submit.prevent="save">
                    <div class="modal-header">
                        <h2 class="modal-title h5" id="passwordTitle">{{ hasPassword ? $t('password.change') : $t('password.set') }}</h2>
                        <button type="button" class="btn-close" :aria-label="$t('common.close')" @click="close"></button>
                    </div>
                    <div class="modal-body">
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

                        <div class="mb-0">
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
                        <p class="small text-body-secondary mt-3 mb-0">{{ $t('password.otherDevices') }}</p>
                    </div>
                    <div class="modal-footer">
                        <button type="button" class="btn btn-secondary" :disabled="busy" @click="close">{{ $t('common.cancel') }}</button>
                        <button type="submit" class="btn btn-primary" :disabled="busy">
                            <span class="spinner-border spinner-border-sm me-2" v-if="busy"></span>
                            {{ $t('common.save') }}
                        </button>
                    </div>
                </form>
            </div>
        </div>
        <div class="modal-backdrop show"></div>
    </Teleport>
</template>

<script setup>
// Sets or changes the signed-in user's own password
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { t } from '../i18n.js';
import { PASSWORD_MAX, PASSWORD_MIN, changePassword, currentUser, successMessage } from '../store.js';

const emit = defineEmits(['close']);

// Remembered when the dialog opens, so the title doesn't change after saving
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

function close() {
    if (!busy.value) {
        emit('close');
    }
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
        successMessage.value = hasPassword ? t('password.changed') : t('password.saved');
        busy.value = false;
        close();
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

function onKeydown(e) {
    if (e.key === 'Escape') {
        close();
    }
}

onMounted(() => {
    document.body.classList.add('modal-open'); // stops the page behind from scrolling
    document.addEventListener('keydown', onKeydown);
    (firstEl.value ?? newEl.value)?.focus();
});

onBeforeUnmount(() => {
    document.body.classList.remove('modal-open');
    document.removeEventListener('keydown', onKeydown);
});
</script>
