<template>
    <div>
        <!-- Find a worker and invite them -->
        <form class="card mb-4" novalidate @submit.prevent="invite(query)">
            <div class="card-header">{{ $t('workers.invite') }}</div>
            <div class="card-body">
                <label for="workerSearch" class="form-label">{{ $t('workers.searchLabel') }}</label>
                <div class="input-group" :class="{ 'has-validation': inviteError }">
                    <input
                        type="search"
                        id="workerSearch"
                        class="form-control"
                        :class="{ 'is-invalid': inviteError }"
                        maxlength="50"
                        autocomplete="off"
                        :placeholder="$t('workers.searchPlaceholder')"
                        v-model="query"
                    >
                    <button type="submit" class="btn btn-primary" :disabled="busy || !query.trim()">{{ $t('workers.inviteButton') }}</button>
                    <ul class="invalid-feedback mb-0" v-if="inviteError">
                        <li>{{ inviteError }}</li>
                    </ul>
                </div>

                <!-- Up to 5 matching accounts while typing -->
                <ul class="list-group mt-2" v-if="results.length">
                    <li class="list-group-item d-flex flex-wrap justify-content-between align-items-center gap-2" v-for="user in results" :key="user.id">
                        <span class="fw-semibold">{{ user.username }}</span>
                        <span class="d-flex align-items-center gap-2">
                            <span class="badge text-bg-secondary" v-if="user.status && !canInvite(user)">{{ $t(`workers.status.${user.status}`) }}</span>
                            <button type="button" class="btn btn-sm btn-outline-primary" v-if="canInvite(user)" :disabled="busy" @click="invite(user.username)">
                                {{ $t('workers.inviteButton') }}
                            </button>
                        </span>
                    </li>
                </ul>
                <p class="form-text mb-0 mt-2" v-else-if="searched && query.trim()">{{ $t('workers.noMatch', { name: query.trim() }) }}</p>
                <p class="form-text mb-0 mt-2" v-else>{{ $t('workers.searchHint') }}</p>
            </div>
        </form>

        <!-- Working for the company -->
        <h2 class="h6 text-body-secondary mb-2">{{ $t('workers.list') }}</h2>
        <p class="text-body-secondary" v-if="!active.length">{{ $t('workers.none') }}</p>
        <ul class="list-group mb-4" v-else>
            <li class="list-group-item d-flex flex-wrap justify-content-between align-items-center gap-2" v-for="worker in active" :key="worker.id">
                <div class="fw-semibold">{{ worker.username }}</div>
                <div class="d-flex flex-wrap align-items-center gap-2">
                    <span class="badge text-bg-warning" v-if="unpaidOf(worker.id).length">
                        {{ $t('workers.unpaid', { n: unpaidOf(worker.id).length, total: formatTotals(unpaidOf(worker.id)) }) }}
                    </span>
                    <span class="badge text-bg-secondary" v-else>{{ $t('workers.nothingUnpaid') }}</span>
                    <ConfirmButton
                        button-class="btn btn-sm btn-outline-danger"
                        :title="$t('workers.removeHint')"
                        :disabled="busy"
                        @confirm="act(worker, api.removeWorker, 'workers.removedMessage', 'workers.errRemove')"
                    >
                        {{ $t('workers.remove') }}
                    </ConfirmButton>
                </div>
            </li>
        </ul>

        <!-- Invites waiting for an answer -->
        <template v-if="invited.length">
            <h2 class="h6 text-body-secondary mb-2">{{ $t('workers.invitedTitle') }}</h2>
            <ul class="list-group mb-4">
                <li class="list-group-item d-flex flex-wrap justify-content-between align-items-center gap-2" v-for="worker in invited" :key="worker.id">
                    <div>
                        <div class="fw-semibold">{{ worker.username }}</div>
                        <small class="text-body-secondary">
                            {{ $t('workers.invitedOn', { date: formatDateTime(worker.invited_at) }) }}
                            <template v-if="worker.reminded_at"> · {{ $t('workers.remindedOn', { date: formatDateTime(worker.reminded_at) }) }}</template>
                        </small>
                    </div>
                    <div class="d-flex flex-wrap align-items-center gap-2">
                        <button
                            type="button"
                            class="btn btn-sm btn-outline-secondary"
                            v-if="!worker.reminded_at"
                            :title="$t('workers.remindHint')"
                            :disabled="busy"
                            @click="act(worker, api.remindWorker, 'workers.remindedMessage', 'workers.errRemind')"
                        >
                            {{ $t('workers.remind') }}
                        </button>
                        <ConfirmButton
                            button-class="btn btn-sm btn-outline-danger"
                            :disabled="busy"
                            @confirm="act(worker, api.cancelInvite, 'workers.cancelledMessage', 'workers.errCancel')"
                        >
                            {{ $t('workers.cancelInvite') }}
                        </ConfirmButton>
                    </div>
                </li>
            </ul>
        </template>

        <!-- Former workers and refused invites -->
        <template v-if="former.length">
            <h2 class="h6 text-body-secondary mb-1">{{ $t('workers.formerTitle') }}</h2>
            <p class="small text-body-secondary mb-2">{{ $t('workers.formerHint') }}</p>
            <ul class="list-group">
                <li class="list-group-item d-flex flex-wrap justify-content-between align-items-center gap-2" v-for="worker in former" :key="worker.id">
                    <div class="text-body-secondary">
                        <span class="fw-semibold">{{ worker.username }}</span>
                        <small class="ms-2">{{ $t(`workers.status.${worker.status}`) }}</small>
                    </div>
                    <div class="d-flex flex-wrap align-items-center gap-2">
                        <span class="badge text-bg-warning" v-if="unpaidOf(worker.id).length">
                            {{ $t('workers.unpaid', { n: unpaidOf(worker.id).length, total: formatTotals(unpaidOf(worker.id)) }) }}
                        </span>
                        <button type="button" class="btn btn-sm btn-outline-secondary" :disabled="busy" @click="invite(worker.username)">{{ $t('workers.inviteAgain') }}</button>
                    </div>
                </li>
            </ul>
        </template>
    </div>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue';
import { api } from '../api.js';
import { t } from '../i18n.js';
import { error, formatDateTime, formatTotals, jobs, run, successMessage, workers } from '../store.js';
import ConfirmButton from './ConfirmButton.vue';

const SEARCH_DELAY_MS = 250;
// What the server's "can't invite" answers mean
const INVITE_ERRORS = {
    user_not_found: 'workers.errNotFound',
    already_member: 'workers.errAlreadyMember',
    already_invited: 'workers.errAlreadyInvited',
    refused_recently: 'workers.errRefusedRecently',
    blocked: 'workers.errBlocked',
};

const busy = ref(false);
const query = ref('');
const results = ref([]);
const searched = ref(false); // a search for the current text has come back
const inviteError = ref('');
let searchTimer = null;
let searchNumber = 0;

// ---------- Search while typing ----------

watch(query, value => {
    inviteError.value = '';
    searched.value = false;
    clearTimeout(searchTimer);
    const text = value.trim();
    if (!text) {
        results.value = [];
        return;
    }
    searchTimer = setTimeout(() => {
        search(text);
    }, SEARCH_DELAY_MS);
});

async function search(text) {
    const number = ++searchNumber;
    try {
        const found = await api.searchUsers(text);
        // An older search that comes back late doesn't replace a newer one
        if (number === searchNumber) {
            results.value = found;
            searched.value = true;
        }
    }
    catch (e) {
        console.error(e);
    }
}

onBeforeUnmount(() => {
    clearTimeout(searchTimer);
});

// Invited again: after a refusal (the server checks the 7 days), after leaving, or after being removed
function canInvite(user) {
    return user.status === null || ['refused', 'left', 'removed', 'cancelled'].includes(user.status);
}

// ---------- Lists ----------

const active = computed(() => {
    return workers.value.filter(w => w.status === 'active');
});

const invited = computed(() => {
    return workers.value.filter(w => w.status === 'invited');
});

const former = computed(() => {
    return workers.value.filter(w => ['left', 'removed', 'refused'].includes(w.status));
});

function unpaidOf(workerId) {
    return jobs.value.filter(job => job.worker_id === workerId && job.payment_id === null);
}

function replaceWorker(updated) {
    const others = workers.value.filter(w => w.id !== updated.id);
    workers.value = [...others, updated].sort((a, b) => a.username.localeCompare(b.username));
}

// ---------- Actions ----------

async function invite(username) {
    const name = username.trim();
    if (!name) {
        return;
    }
    busy.value = true;
    inviteError.value = '';
    successMessage.value = '';
    await run(async () => {
        try {
            const member = await api.inviteWorker(name);
            replaceWorker(member);
            successMessage.value = t('workers.invitedMessage', { name: member.username });
            query.value = '';
        }
        catch (e) {
            if (INVITE_ERRORS[e.detail]) {
                // Shown under the search field instead of as an alert
                inviteError.value = t(INVITE_ERRORS[e.detail], { name });
                return;
            }
            throw e;
        }
    }, t('workers.errInvite'));
    busy.value = false;
}

async function act(worker, action, messageKey, failKey) {
    busy.value = true;
    successMessage.value = '';
    await run(async () => {
        try {
            replaceWorker(await action(worker.id));
            successMessage.value = t(messageKey, { name: worker.username });
        }
        catch (e) {
            if (e.status === 409) {
                // The worker answered meanwhile: show what is true now
                workers.value = await api.listWorkers();
                error.value = t('workers.statusChanged', { name: worker.username });
                return;
            }
            throw e;
        }
    }, t(failKey));
    busy.value = false;
}
</script>
