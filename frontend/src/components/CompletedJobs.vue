<template>
    <div>
        <JobFilter v-model="filter" :workers="isAdmin ? sectionOwners : []" :companies="isAdmin ? [] : sectionOwners" />

        <p class="text-body-secondary" v-if="filterActive && !matchedJobs.length">{{ $t('completed.noMatch') }}</p>

        <!-- ===== Job groups (admin: one section per worker; worker: one section per company) ===== -->
        <template v-if="filter.mode === 'group'">
            <section class="worker-section mb-5" v-for="section in sections" :key="section.key">
                <h2 class="h5 d-flex flex-wrap align-items-center gap-2 mb-3" v-if="sections.length > 1 || isAdmin">
                    {{ section.title }}
                    <span class="badge rounded-pill text-bg-secondary fs-6 fw-normal" v-if="section.status !== 'active'">
                        {{ $t(`completed.membership.${section.status}`) }}
                    </span>
                    <span class="badge rounded-pill text-bg-warning fs-6 fw-normal" v-if="section.allUnpaid.length">
                        {{ $t('completed.unpaidCount', { n: section.allUnpaid.length }) }}
                    </span>
                </h2>

                <!-- Unpaid jobs: everything completed since the last payment, listed one by one -->
                <section class="card mb-4" v-if="!filterActive || section.unpaid.length">
                    <div class="card-header d-flex flex-wrap justify-content-between align-items-center gap-2">
                        <div class="d-flex align-items-center gap-2">
                            <span class="badge text-bg-warning">{{ $t('common.unpaid') }}</span>
                            <span class="text-body-secondary">{{ jobCount(section.unpaid.length) }}</span>
                        </div>
                        <div class="d-flex align-items-center gap-3">
                            <span class="fw-bold">{{ formatTotals(section.unpaid) }}</span>
                            <ConfirmButton
                                v-if="isAdmin"
                                button-class="btn btn-success btn-sm"
                                :title="filterActive ? $t('completed.clearFilterToPay') : undefined"
                                :disabled="!section.allUnpaid.length || filterActive || busy"
                                @confirm="markWorkerPaid(section)"
                            >
                                {{ $t('completed.markPaid') }}
                            </ConfirmButton>
                        </div>
                    </div>
                    <div class="card-body py-2 small text-body-secondary border-bottom" v-if="isAdmin && filterActive">
                        {{ $t('completed.clearFilterHint') }}
                    </div>
                    <p class="card-body text-body-secondary mb-0" v-if="!section.unpaid.length">{{ $t('completed.noUnpaid') }}</p>
                    <ul class="list-group list-group-flush" v-else>
                        <li
                            class="list-group-item job-row d-flex justify-content-between align-items-center gap-2"
                            :class="{ match: filterActive }"
                            v-for="job in section.unpaid"
                            :key="job.id"
                            v-bind="rowProps(job)"
                        >
                            <JobLine :job="job" />
                            <div class="d-flex align-items-center gap-3">
                                <span class="fw-semibold text-nowrap">{{ formatPrice(job.total, job.currency) }}</span>
                                <button
                                    type="button"
                                    class="btn btn-sm btn-outline-secondary"
                                    v-if="canChange(job)"
                                    :disabled="busy"
                                    @click.stop="editJobId = job.id"
                                >
                                    {{ $t('common.edit') }}
                                </button>
                                <ConfirmButton
                                    @click.stop
                                    v-if="canChange(job)"
                                    button-class="btn-close"
                                    :title="$t('common.delete')"
                                    :disabled="busy"
                                    @confirm="removeJob(job)"
                                />
                            </div>
                        </li>
                    </ul>
                </section>

                <!-- Paid batches, newest first, each collapsed into one row -->
                <h3 class="h6 text-body-secondary mb-2" v-if="section.batches.length">{{ $t('common.paid') }}</h3>
                <div class="list-group">
                    <div class="list-group-item p-0" v-for="batch in section.batches" :key="batch.payment.id">
                        <button
                            type="button"
                            class="batch-toggle btn w-100 d-flex flex-wrap justify-content-between align-items-center gap-2 px-3 py-2 text-start"
                            :aria-expanded="isOpen(batch.payment.id)"
                            @click="toggle(batch.payment.id)"
                        >
                            <span class="d-flex align-items-center gap-2">
                                <span class="chevron" :class="{ open: isOpen(batch.payment.id) }"></span>
                                <span class="badge text-bg-success">{{ $t('common.paid') }}</span>
                                <span>{{ formatDateTime(batch.payment.paid_at) }}</span>
                                <span class="text-body-secondary">· {{ jobCount(batch.jobs.length) }}</span>
                                <span class="badge rounded-pill text-bg-primary" v-if="filterActive">
                                    {{ $t('completed.matching', { n: batch.matchCount }) }}
                                </span>
                            </span>
                            <span class="fw-bold">{{ formatTotals(batch.jobs) }}</span>
                        </button>
                        <div class="border-top" v-if="isOpen(batch.payment.id)">
                            <ul class="list-group list-group-flush">
                                <li
                                    class="list-group-item job-row d-flex justify-content-between align-items-center gap-2 ps-5"
                                    :class="{ match: filterActive && matchedIds.has(job.id) }"
                                    v-for="job in batch.jobs"
                                    :key="job.id"
                                    v-bind="rowProps(job)"
                                >
                                    <JobLine :job="job" />
                                    <span class="text-nowrap">{{ formatPrice(job.total, job.currency) }}</span>
                                </li>
                            </ul>
                            <div class="px-3 py-2 border-top text-end" v-if="isAdmin">
                                <ConfirmButton button-class="btn btn-outline-danger btn-sm" :disabled="busy" @confirm="undoPayment(batch)">
                                    {{ $t('completed.undoPayment') }}
                                </ConfirmButton>
                            </div>
                        </div>
                    </div>
                </div>
            </section>
            <p class="text-body-secondary" v-if="isAdmin && !sectionOwners.length">
                {{ $t('completed.noWorkers') }}
            </p>
            <p class="text-body-secondary" v-if="!isAdmin && !sections.length && !filterActive">
                {{ $t('completed.noJobs') }}
            </p>
        </template>

        <!-- ===== Individual jobs ===== -->
        <template v-else-if="matchedJobs.length">
            <div class="d-flex justify-content-between align-items-center mb-2">
                <span class="text-body-secondary">{{ jobCount(matchedJobs.length) }}</span>
                <span class="fw-bold">{{ formatTotals(matchedJobs) }}</span>
            </div>
            <ul class="list-group">
                <li
                    class="list-group-item job-row d-flex justify-content-between align-items-center gap-2"
                    v-for="job in matchedJobs"
                    :key="job.id"
                    v-bind="rowProps(job)"
                >
                    <div class="d-flex align-items-center gap-3">
                        <span class="badge text-bg-success" v-if="paymentOf(job)">
                            {{ $t('common.paidOn', { date: formatDateTime(paymentOf(job).paid_at) }) }}
                        </span>
                        <span class="badge text-bg-warning" v-else>{{ $t('common.unpaid') }}</span>
                        <JobLine :job="job" :show-worker="isAdmin" :show-company="!isAdmin && sections.length > 1" />
                    </div>
                    <div class="d-flex align-items-center gap-3">
                        <span class="fw-semibold text-nowrap">{{ formatPrice(job.total, job.currency) }}</span>
                        <button
                            type="button"
                            class="btn btn-sm btn-outline-secondary"
                            v-if="canChange(job)"
                            :disabled="busy"
                            @click.stop="editJobId = job.id"
                        >
                            {{ $t('common.edit') }}
                        </button>
                        <ConfirmButton
                            @click.stop
                            v-if="canChange(job)"
                            button-class="btn-close"
                            :title="$t('common.delete')"
                            :disabled="busy"
                            @confirm="removeJob(job)"
                        />
                    </div>
                </li>
            </ul>
        </template>
        <p class="text-body-secondary" v-else-if="!filterActive">{{ $t('completed.noJobs') }}</p>

        <EditJobModal v-if="editJob" :job="editJob" @close="editJobId = null" />
        <JobDetailsModal v-if="openJob" :job="openJob" :payment="paymentOf(openJob)" :show-worker="isAdmin" @close="openJobId = null" />
    </div>
</template>

<script setup>
import { computed, h, ref, watch } from 'vue';
import { api } from '../api.js';
import { t } from '../i18n.js';
import { emptyFilter, isFilterActive, jobMatches } from '../filter.js';
import ConfirmButton from './ConfirmButton.vue';
import EditJobModal from './EditJobModal.vue';
import JobDetailsModal from './JobDetailsModal.vue';
import JobFilter from './JobFilter.vue';
import {
    error,
    formatDateTime,
    formatPrice,
    formatTotals,
    jobs,
    companies,
    payments,
    reloadSharedLists,
    run,
    successMessage,
    workers,
} from '../store.js';

const props = defineProps({
    isAdmin: { type: Boolean, required: true },
});

// Task name with date and quantity underneath, shared by every list
const JobLine = props => {
    return h('div', [
        h('div', { class: 'fw-semibold' }, props.showWorker
            ? `${props.job.task_name} · ${props.job.worker_name}`
            : (props.showCompany ? `${props.job.task_name} · ${props.job.company_name}` : props.job.task_name)),
        h('small', { class: 'text-body-secondary' },
            `${props.job.completion_date} · ${props.job.quantity} × ${formatPrice(props.job.unit_price, props.job.currency)}`
            + (props.job.details?.length ? ` · ${t('completed.details', props.job.details.length)}` : '')),
    ]);
};
JobLine.props = ['job', 'showWorker', 'showCompany'];

const busy = ref(false);

// Job shown in the details pop-up
const openJobId = ref(null);
const openJob = computed(() => {
    return jobs.value.find(job => job.id === openJobId.value) ?? null;
});

// Click or Enter/Space on a row opens its details
function rowProps(job) {
    return {
        role: 'button',
        tabindex: 0,
        'aria-label': t('completed.showDetails', { name: job.task_name }),
        onClick: () => {
            openJobId.value = job.id;
        },
        onKeydown: e => {
            if (e.target === e.currentTarget && (e.key === 'Enter' || e.key === ' ')) {
                e.preventDefault();
                openJobId.value = job.id;
            }
        },
    };
}

// Worker's own unpaid entry being edited (closes by itself if the entry is paid or deleted meanwhile)
const editJobId = ref(null);
const editJob = computed(() => {
    return jobs.value.find(job => job.id === editJobId.value && job.payment_id === null) ?? null;
});

const filter = ref(emptyFilter());

// Batches the user opened (no filter) / closed (while filtering, matching batches start open)
const openIds = ref(new Set());
const closedWhileFiltering = ref(new Set());

const filterActive = computed(() => {
    return isFilterActive(filter.value);
});

const paymentsById = computed(() => {
    return new Map(payments.value.map(p => [p.id, p]));
});

function paymentOf(job) {
    if (job.payment_id === null) {
        return null;
    }
    return paymentsById.value.get(job.payment_id) ?? null;
}

const matchedJobs = computed(() => {
    return jobs.value.filter(job => jobMatches(job, paymentOf(job), filter.value));
});

const matchedIds = computed(() => {
    return new Set(matchedJobs.value.map(job => job.id));
});

// Who the sections are for: the admin sees each worker who has joined the company; a worker sees each
// company they have joined. Current ones first, then former ones; alphabetical within each.
const sectionOwners = computed(() => {
    const list = props.isAdmin
        ? workers.value.filter(w => w.joined)
        : companies.value.filter(c => c.joined);
    const name = owner => (props.isAdmin ? owner.username : owner.company_name);
    return [...list].sort((a, b) => ((b.status === 'active') - (a.status === 'active')) || name(a).localeCompare(name(b)));
});

// Inside a section, unpaid jobs are returned one by one and a matching paid job returns its whole group.
const sections = computed(() => {
    const result = [];
    for (const owner of sectionOwners.value) {
        const id = props.isAdmin ? owner.id : owner.company_id;
        const belongs = item => (props.isAdmin ? item.worker_id : item.company_id) === id;
        const allUnpaid = jobs.value.filter(job => job.payment_id === null && belongs(job));
        const unpaid = allUnpaid.filter(job => matchedIds.value.has(job.id));
        let batches = payments.value.filter(belongs).map(payment => {
            const batchJobs = jobs.value.filter(job => job.payment_id === payment.id);
            const matchCount = batchJobs.filter(job => matchedIds.value.has(job.id)).length;
            return { payment, jobs: batchJobs, matchCount };
        });
        // A former worker / company only keeps a section while there are jobs
        if (owner.status !== 'active' && !jobs.value.some(belongs)) {
            continue;
        }
        if (filterActive.value) {
            batches = batches.filter(batch => batch.matchCount > 0);
            // While filtering, hide sections with nothing that matches
            if (!unpaid.length && !batches.length) {
                continue;
            }
        }
        result.push({
            key: id,
            title: props.isAdmin ? owner.username : owner.company_name,
            status: owner.status,
            worker: props.isAdmin ? owner : null,
            allUnpaid,
            unpaid,
            batches,
        });
    }
    return result;
});

// Workers can change or delete an unpaid entry while they still work for its company
const activeCompanyIds = computed(() => {
    return new Set(companies.value.filter(c => c.status === 'active').map(c => c.company_id));
});

function canChange(job) {
    return !props.isAdmin && job.payment_id === null && activeCompanyIds.value.has(job.company_id);
}

// A new filter opens every matching group again
watch(filter, () => {
    closedWhileFiltering.value = new Set();
}, { deep: true });

function jobCount(n) {
    return t('common.jobs', n);
}

function isOpen(id) {
    if (filterActive.value) {
        return !closedWhileFiltering.value.has(id);
    }
    return openIds.value.has(id);
}

function toggle(id) {
    const set = filterActive.value ? closedWhileFiltering : openIds;
    const next = new Set(set.value);
    if (next.has(id)) {
        next.delete(id);
    }
    else {
        next.add(id);
    }
    set.value = next;
}

async function withBusy(action) {
    busy.value = true;
    successMessage.value = '';
    try {
        await action();
    }
    finally {
        busy.value = false;
    }
}

function markWorkerPaid(section) {
    const count = section.allUnpaid.length;
    const worker = section.worker;
    const expectedJobs = Object.fromEntries(section.allUnpaid.map(job => [job.id, job.revision]));
    withBusy(() => {
        return run(async () => {
            let payment;
            try {
                payment = await api.markWorkerPaid(worker.id, expectedJobs);
            }
            catch (e) {
                if (e.status === 409 && e.detail === 'worker_editing') {
                    // Nothing was paid; the worker is changing an entry right now
                    error.value = t('completed.workerEditing', { name: worker.username });
                    return;
                }
                if (e.status === 409) {
                    // The unpaid jobs changed since this page last loaded: nothing was paid. Show the current list.
                    await reloadSharedLists();
                    error.value = t('completed.unpaidChanged', { name: worker.username });
                    return;
                }
                throw e;
            }
            for (const job of jobs.value) {
                if (job.payment_id === null && job.worker_id === worker.id) {
                    job.payment_id = payment.id;
                }
            }
            payments.value.unshift(payment);
            successMessage.value = t('completed.paidMessage', { jobs: jobCount(count), name: worker.username });
        }, t('completed.errPay'));
    });
}

function undoPayment(batch) {
    withBusy(() => {
        return run(async () => {
            await api.undoPayment(batch.payment.id);
            for (const job of jobs.value) {
                if (job.payment_id === batch.payment.id) {
                    job.payment_id = null;
                }
            }
            payments.value = payments.value.filter(p => p.id !== batch.payment.id);
            successMessage.value = t('completed.undoMessage');
        }, t('completed.errUndo'));
    });
}

function removeJob(job) {
    withBusy(() => {
        return run(async () => {
            await api.deleteJob(job.id);
            jobs.value = jobs.value.filter(j => j.id !== job.id);
        }, t('completed.errDelete'));
    });
}
</script>
