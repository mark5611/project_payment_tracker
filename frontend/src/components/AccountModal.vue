<template>
    <Teleport to="body">
        <div class="modal d-block" tabindex="-1" role="dialog" aria-modal="true" aria-labelledby="accountTitle" @click.self="close">
            <div class="modal-dialog modal-dialog-centered modal-dialog-scrollable">
                <div class="modal-content">
                    <div class="modal-header">
                        <div>
                            <h2 class="modal-title h5" id="accountTitle">{{ $t('account.title') }}</h2>
                            <small class="text-body-secondary">{{ currentUser.username }} · {{ currentUser.company_name }}</small>
                        </div>
                        <button type="button" class="btn-close" :aria-label="$t('common.close')" @click="close" ref="closeEl"></button>
                    </div>

                    <div class="modal-body">
                        <div class="alert alert-success py-2" role="status" v-if="message">{{ message }}</div>
                        <div class="alert alert-danger py-2" role="alert" v-if="errorText">{{ errorText }}</div>

                        <!-- Email -->
                        <section class="mb-4">
                            <h3 class="h6">{{ $t('common.email') }}</h3>
                            <p class="mb-2" v-if="currentUser.email">
                                {{ currentUser.email }}
                                <span class="badge text-bg-success ms-1">{{ $t('account.confirmed') }}</span>
                            </p>
                            <p class="text-body-secondary mb-2" v-else>{{ $t('account.noEmail') }}</p>

                            <div class="alert alert-info bg-transparent py-2" v-if="currentUser.pending_email">
                                <div>{{ $t('account.pending', { email: currentUser.pending_email }) }}</div>
                                <div class="d-flex flex-wrap gap-2 mt-2">
                                    <button type="button" class="btn btn-sm btn-outline-primary" :disabled="busy" @click="resend">{{ $t('account.resend') }}</button>
                                    <button type="button" class="btn btn-sm btn-outline-secondary" :disabled="busy" @click="cancelPending">{{ $t('account.cancelChange') }}</button>
                                </div>
                            </div>

                            <form class="d-flex flex-wrap align-items-start gap-2" novalidate @submit.prevent="saveEmail">
                                <div class="flex-grow-1">
                                    <label for="accountEmail" class="visually-hidden">{{ $t('account.newEmail') }}</label>
                                    <input
                                        type="email"
                                        id="accountEmail"
                                        class="form-control form-control-sm"
                                        :class="{ 'is-invalid': emailError }"
                                        autocomplete="email"
                                        maxlength="254"
                                        :placeholder="currentUser.email ? $t('account.newEmail') : $t('account.addEmail')"
                                        v-model="emailInput"
                                    >
                                    <ul class="invalid-feedback mb-0" v-if="emailError">
                                        <li>{{ emailError }}</li>
                                    </ul>
                                </div>
                                <button type="submit" class="btn btn-sm btn-primary" :disabled="busy">{{ $t('account.sendLink') }}</button>
                                <ConfirmButton
                                    v-if="currentUser.email"
                                    button-class="btn btn-sm btn-outline-danger"
                                    :disabled="busy"
                                    @confirm="removeEmail"
                                >
                                    {{ $t('account.removeEmail') }}
                                </ConfirmButton>
                            </form>
                            <div class="form-text">{{ $t('account.emailHint') }}</div>
                        </section>

                        <!-- Notifications -->
                        <section class="mb-4">
                            <h3 class="h6">{{ $t('account.notifications') }}</h3>
                            <div class="form-check">
                                <input
                                    type="checkbox"
                                    id="notify"
                                    class="form-check-input"
                                    :checked="currentUser.notify"
                                    :disabled="busy || !currentUser.email"
                                    @change="update({ notify: $event.target.checked })"
                                >
                                <label for="notify" class="form-check-label">{{ $t('account.receive') }}</label>
                            </div>
                            <div class="form-text mt-0">
                                {{ currentUser.email ? (isAdmin ? $t('account.adminHint') : $t('account.workerHint')) : $t('account.needEmail') }}
                            </div>

                            <fieldset class="mt-3" v-if="isAdmin && currentUser.notify" :disabled="busy">
                                <legend class="form-label fs-6 mb-1">{{ $t('account.style') }}</legend>
                                <div class="form-check" v-for="style in STYLES" :key="style">
                                    <input
                                        type="radio"
                                        :id="`style-${style}`"
                                        name="notifyStyle"
                                        class="form-check-input"
                                        :value="style"
                                        :checked="currentUser.notify_style === style"
                                        @change="update({ notify_style: style })"
                                    >
                                    <label :for="`style-${style}`" class="form-check-label">{{ $t(`account.style_${style}`) }}</label>
                                </div>
                                <div class="d-flex align-items-center gap-2 mt-2 ms-4" v-if="currentUser.notify_style === 'daily'">
                                    <label for="digestHour" class="form-label mb-0 small">{{ $t('account.sendAt') }}</label>
                                    <select
                                        id="digestHour"
                                        class="form-select form-select-sm w-auto"
                                        :value="currentUser.digest_hour"
                                        @change="update({ digest_hour: Number($event.target.value) })"
                                    >
                                        <option v-for="hour in 24" :key="hour - 1" :value="hour - 1">{{ String(hour - 1).padStart(2, '0') }}:00</option>
                                    </select>
                                    <small class="text-body-secondary">{{ $t('account.timeZone') }}</small>
                                </div>
                                <div class="form-text">{{ $t('account.emptySkipped') }}</div>
                            </fieldset>
                        </section>

                        <!-- Password -->
                        <section>
                            <h3 class="h6">{{ $t('password.password') }}</h3>
                            <PasswordForm v-if="showPasswordForm" @saved="passwordSaved" @cancel="showPasswordForm = false" />
                            <template v-else>
                                <p class="small text-warning-emphasis mb-2" v-if="!currentUser.has_password">{{ $t('password.missing') }}</p>
                                <button type="button" class="btn btn-sm btn-outline-secondary" @click="openPasswordForm">
                                    {{ currentUser.has_password ? $t('password.change') : $t('password.set') }}
                                </button>
                            </template>
                        </section>
                    </div>

                    <div class="modal-footer">
                        <button type="button" class="btn btn-secondary" @click="close">{{ $t('common.close') }}</button>
                    </div>
                </div>
            </div>
        </div>
        <div class="modal-backdrop show"></div>
    </Teleport>
</template>

<script setup>
// The signed-in user's own settings: email (confirmed by a link), email notifications and password
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { api } from '../api.js';
import { t } from '../i18n.js';
import { currentUser } from '../store.js';
import ConfirmButton from './ConfirmButton.vue';
import PasswordForm from './PasswordForm.vue';

const props = defineProps({
    // Opens with the password form already showing (from the "set a password" banner)
    startWithPassword: { type: Boolean, default: false },
});
const emit = defineEmits(['close']);

const STYLES = ['each', 'hourly', 'daily'];
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const isAdmin = computed(() => {
    return currentUser.value.role === 'admin';
});

const emailInput = ref('');
const emailError = ref('');
const busy = ref(false);
const message = ref('');
const errorText = ref('');
const showPasswordForm = ref(props.startWithPassword);
const closeEl = ref(null);

function clearNotes() {
    message.value = '';
    errorText.value = '';
}

// Runs an account change; the server answers with the updated account
async function act(action, success) {
    clearNotes();
    busy.value = true;
    try {
        currentUser.value = await action();
        if (success) {
            message.value = success;
        }
        return true;
    }
    catch (e) {
        if (e.status === 429) {
            errorText.value = t('account.tooManyEmails');
        }
        else {
            console.error(e);
            errorText.value = t('account.failed');
        }
        return false;
    }
    finally {
        busy.value = false;
    }
}

async function saveEmail() {
    emailError.value = '';
    const email = emailInput.value.trim();
    if (!EMAIL_PATTERN.test(email)) {
        emailError.value = t('account.invalidEmail');
        return;
    }
    const ok = await act(() => api.changeEmail(email), t('account.linkSent', { email }));
    if (ok) {
        emailInput.value = '';
    }
}

function resend() {
    act(() => api.resendEmail(), t('account.linkSent', { email: currentUser.value.pending_email }));
}

function cancelPending() {
    // Sending the current address (or none) drops the waiting change
    act(() => api.changeEmail(currentUser.value.email ?? ''));
}

function removeEmail() {
    act(() => api.changeEmail(''), t('account.emailRemoved'));
}

function update(data) {
    act(() => api.updateAccount(data), t('account.saved'));
}

function openPasswordForm() {
    clearNotes();
    showPasswordForm.value = true;
}

function passwordSaved(text) {
    showPasswordForm.value = false;
    message.value = text;
}

function close() {
    emit('close');
}

function onKeydown(e) {
    if (e.key === 'Escape') {
        close();
    }
}

onMounted(() => {
    document.body.classList.add('modal-open'); // stops the page behind from scrolling
    document.addEventListener('keydown', onKeydown);
    if (!showPasswordForm.value) {
        closeEl.value?.focus();
    }
});

onBeforeUnmount(() => {
    document.body.classList.remove('modal-open');
    document.removeEventListener('keydown', onKeydown);
});
</script>
