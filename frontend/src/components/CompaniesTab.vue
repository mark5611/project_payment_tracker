<template>
    <div>
        <!-- Invites -->
        <h2 class="h6 text-body-secondary mb-2">{{ $t('companies.invites') }}</h2>
        <p class="text-body-secondary" v-if="!invites.length">{{ $t('companies.noInvites') }}</p>
        <ul class="list-group mb-4" v-else>
            <li class="list-group-item d-flex flex-wrap justify-content-between align-items-center gap-2" v-for="c in invites" :key="c.company_id">
                <div>
                    <div class="fw-semibold">
                        {{ c.company_name }}
                        <span class="badge text-bg-warning ms-1" v-if="c.reminded_at">{{ $t('companies.reminder') }}</span>
                    </div>
                    <small class="text-body-secondary">{{ $t('companies.invitedOn', { date: formatDateTime(c.reminded_at ?? c.invited_at) }) }}</small>
                </div>
                <div class="d-flex flex-wrap align-items-center gap-2">
                    <button type="button" class="btn btn-sm btn-success" :disabled="busy" @click="accept(c)">{{ $t('companies.join') }}</button>
                    <button type="button" class="btn btn-sm btn-outline-secondary" :disabled="busy" @click="refuse(c, false)">{{ $t('companies.refuse') }}</button>
                    <ConfirmButton
                        button-class="btn btn-sm btn-outline-danger"
                        :title="$t('companies.blockHint')"
                        :disabled="busy"
                        @confirm="refuse(c, true)"
                    >
                        {{ $t('companies.refuseBlock') }}
                    </ConfirmButton>
                </div>
            </li>
        </ul>

        <!-- Current companies -->
        <h2 class="h6 text-body-secondary mb-2">{{ $t('companies.current') }}</h2>
        <p class="text-body-secondary" v-if="!current.length">{{ $t('companies.noCurrent') }}</p>
        <ul class="list-group mb-4" v-else>
            <li class="list-group-item d-flex flex-wrap justify-content-between align-items-center gap-2" v-for="c in current" :key="c.company_id">
                <div class="fw-semibold">{{ c.company_name }}</div>
                <div class="d-flex flex-wrap align-items-center gap-2">
                    <span class="badge text-bg-warning" v-if="unpaidAt(c).length">
                        {{ $t('workers.unpaid', { n: unpaidAt(c).length, total: formatTotals(unpaidAt(c)) }) }}
                    </span>
                    <ConfirmButton
                        button-class="btn btn-sm btn-outline-danger"
                        :title="$t('companies.leaveHint')"
                        :disabled="busy"
                        @confirm="leave(c)"
                    >
                        {{ $t('companies.leave') }}
                    </ConfirmButton>
                </div>
            </li>
        </ul>

        <!-- Former companies and blocked ones -->
        <template v-if="former.length">
            <h2 class="h6 text-body-secondary mb-1">{{ $t('companies.former') }}</h2>
            <p class="small text-body-secondary mb-2">{{ $t('companies.formerHint') }}</p>
            <ul class="list-group">
                <li class="list-group-item d-flex flex-wrap justify-content-between align-items-center gap-2" v-for="c in former" :key="c.company_id">
                    <div class="text-body-secondary">
                        <span class="fw-semibold">{{ c.company_name }}</span>
                        <small class="ms-2">{{ $t(`companies.status.${c.status}`) }}</small>
                    </div>
                    <div class="d-flex flex-wrap align-items-center gap-2">
                        <span class="badge text-bg-warning" v-if="unpaidAt(c).length">
                            {{ $t('workers.unpaid', { n: unpaidAt(c).length, total: formatTotals(unpaidAt(c)) }) }}
                        </span>
                        <template v-if="c.blocked">
                            <span class="badge text-bg-secondary">{{ $t('companies.blocked') }}</span>
                            <button type="button" class="btn btn-sm btn-outline-secondary" :disabled="busy" @click="unblock(c)">{{ $t('companies.unblock') }}</button>
                        </template>
                    </div>
                </li>
            </ul>
        </template>
    </div>
</template>

<script setup>
// Workers: invites from companies, the companies they work for, and the ones they left
import { computed, ref } from 'vue';
import { api } from '../api.js';
import { t } from '../i18n.js';
import { companies, formatDateTime, formatTotals, jobs, run, successMessage } from '../store.js';
import ConfirmButton from './ConfirmButton.vue';

const busy = ref(false);

const invites = computed(() => {
    return companies.value.filter(c => c.status === 'invited');
});

const current = computed(() => {
    return companies.value.filter(c => c.status === 'active');
});

const former = computed(() => {
    return companies.value.filter(c => c.status !== 'invited' && c.status !== 'active');
});

function unpaidAt(company) {
    return jobs.value.filter(job => job.company_id === company.company_id && job.payment_id === null);
}

// Runs one change; the server answers with the company's new state
async function change(action, message, failKey) {
    busy.value = true;
    successMessage.value = '';
    await run(async () => {
        const updated = await action();
        const others = companies.value.filter(c => c.company_id !== updated.company_id);
        companies.value = [...others, updated].sort((a, b) => a.company_name.localeCompare(b.company_name));
        successMessage.value = message;
    }, t(failKey));
    busy.value = false;
}

function accept(c) {
    change(() => api.acceptInvite(c.company_id), t('companies.joined', { name: c.company_name }), 'companies.errAnswer');
}

function refuse(c, block) {
    const message = t(block ? 'companies.refusedBlocked' : 'companies.refused', { name: c.company_name });
    change(() => api.refuseInvite(c.company_id, block), message, 'companies.errAnswer');
}

function leave(c) {
    change(() => api.leaveCompany(c.company_id), t('companies.left', { name: c.company_name }), 'companies.errLeave');
}

function unblock(c) {
    change(() => api.unblockCompany(c.company_id), t('companies.unblocked', { name: c.company_name }), 'companies.errAnswer');
}
</script>
