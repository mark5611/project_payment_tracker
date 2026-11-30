<template>
    <div>
        <JobFilter v-model="filter" />

        <p class="text-body-secondary" v-if="filterActive && !matchedJobs.length">No jobs match the filter.</p>

        <!-- ===== Job groups ===== -->
        <template v-if="filter.mode === 'group'">
            <!-- Unpaid jobs: everything completed since the last payment, listed one by one -->
            <section class="card mb-4" v-if="!filterActive || shownUnpaid.length">
                <div class="card-header d-flex flex-wrap justify-content-between align-items-center gap-2">
                    <div class="d-flex align-items-center gap-2">
                        <span class="badge text-bg-warning">Unpaid</span>
                        <span class="text-body-secondary">{{ jobCount(shownUnpaid.length) }}</span>
                    </div>
                    <div class="d-flex align-items-center gap-3">
                        <span class="fw-bold">{{ formatTotals(shownUnpaid) }}</span>
                        <ConfirmButton
                            v-if="isAdmin"
                            button-class="btn btn-success btn-sm"
                            :title="filterActive ? 'Clear the filter to mark jobs as paid' : undefined"
                            :disabled="!unpaidJobs.length || filterActive || busy"
                            @confirm="markAllPaid"
                        >
                            Mark as paid
                        </ConfirmButton>
                    </div>
                </div>
                <div class="card-body py-2 small text-body-secondary border-bottom" v-if="isAdmin && filterActive">
                    Clear the filter to mark jobs as paid. Marking always covers every unpaid job.
                </div>
                <p class="card-body text-body-secondary mb-0" v-if="!shownUnpaid.length">No unpaid jobs.</p>
                <ul class="list-group list-group-flush" v-else>
                    <li
                        class="list-group-item job-row d-flex justify-content-between align-items-center gap-2"
                        :class="{ match: filterActive }"
                        v-for="job in shownUnpaid"
                        :key="job.id"
                        v-bind="rowProps(job)"
                    >
                        <JobLine :job="job" />
                        <div class="d-flex align-items-center gap-3">
                            <span class="fw-semibold text-nowrap">{{ formatPrice(job.total, job.currency) }}</span>
                            <ConfirmButton
                                @click.stop
                                v-if="!isAdmin"
                                button-class="btn-close"
                                title="Delete"
                                :disabled="busy"
                                @confirm="removeJob(job)"
                            />
                        </div>
                    </li>
                </ul>
            </section>

            <!-- Paid batches, newest first, each collapsed into one row -->
            <h2 class="h6 text-body-secondary mb-2" v-if="shownBatches.length">Paid</h2>
            <div class="list-group">
                <div class="list-group-item p-0" v-for="batch in shownBatches" :key="batch.payment.id">
                    <button
                        type="button"
                        class="batch-toggle btn w-100 d-flex flex-wrap justify-content-between align-items-center gap-2 px-3 py-2 text-start"
                        :aria-expanded="isOpen(batch.payment.id)"
                        @click="toggle(batch.payment.id)"
                    >
                        <span class="d-flex align-items-center gap-2">
                            <span class="chevron" :class="{ open: isOpen(batch.payment.id) }"></span>
                            <span class="badge text-bg-success">Paid</span>
                            <span>{{ formatDateTime(batch.payment.paid_at) }}</span>
                            <span class="text-body-secondary">· {{ jobCount(batch.jobs.length) }}</span>
                            <span class="badge rounded-pill text-bg-primary" v-if="filterActive">
                                {{ batch.matchCount }} matching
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
                                Undo payment
                            </ConfirmButton>
                        </div>
                    </div>
                </div>
            </div>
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
                            Paid {{ formatDateTime(paymentOf(job).paid_at) }}
                        </span>
                        <span class="badge text-bg-warning" v-else>Unpaid</span>
                        <JobLine :job="job" />
                    </div>
                    <div class="d-flex align-items-center gap-3">
                        <span class="fw-semibold text-nowrap">{{ formatPrice(job.total, job.currency) }}</span>
                        <ConfirmButton
                            @click.stop
                            v-if="!isAdmin && !paymentOf(job)"
                            button-class="btn-close"
                            title="Delete"
                            :disabled="busy"
                            @confirm="removeJob(job)"
                        />
                    </div>
                </li>
            </ul>
        </template>
        <p class="text-body-secondary" v-else-if="!filterActive">No completed jobs yet.</p>

        <JobDetailsModal v-if="openJob" :job="openJob" :payment="paymentOf(openJob)" @close="openJobId = null" />
    </div>
</template>

<script setup>
import { computed, h, ref, watch } from 'vue';
import { api } from '../api.js';
import { emptyFilter, isFilterActive, jobMatches } from '../filter.js';
import ConfirmButton from './ConfirmButton.vue';
import JobDetailsModal from './JobDetailsModal.vue';
import JobFilter from './JobFilter.vue';
import {
    formatDateTime,
    formatPrice,
    formatTotals,
    jobs,
    payments,
    run,
    successMessage,
} from '../store.js';

defineProps({
    isAdmin: { type: Boolean, required: true },
});

// Task name with date and quantity underneath, shared by every list
const JobLine = props => {
    return h('div', [
        h('div', { class: 'fw-semibold' }, props.job.task_name),
        h('small', { class: 'text-body-secondary' },
            `${props.job.completion_date} · ${props.job.quantity} × ${formatPrice(props.job.unit_price, props.job.currency)}`
            + (props.job.details?.length ? ` · ${props.job.details.length} detail${props.job.details.length === 1 ? '' : 's'}` : '')),
    ]);
};
JobLine.props = ['job'];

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
        'aria-label': `Show details of ${job.task_name}`,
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

const unpaidJobs = computed(() => {
    return jobs.value.filter(job => job.payment_id === null);
});

// Unpaid jobs are returned one by one
const shownUnpaid = computed(() => {
    return unpaidJobs.value.filter(job => matchedIds.value.has(job.id));
});

// A paid job that matches returns its whole group
const shownBatches = computed(() => {
    const batches = payments.value.map(payment => {
        const batchJobs = jobs.value.filter(job => job.payment_id === payment.id);
        const matchCount = batchJobs.filter(job => matchedIds.value.has(job.id)).length;
        return { payment, jobs: batchJobs, matchCount };
    });
    if (!filterActive.value) {
        return batches;
    }
    return batches.filter(batch => batch.matchCount > 0);
});

// A new filter opens every matching group again
watch(filter, () => {
    closedWhileFiltering.value = new Set();
}, { deep: true });

function jobCount(n) {
    return n === 1 ? '1 job' : `${n} jobs`;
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

function markAllPaid() {
    const count = unpaidJobs.value.length;
    withBusy(() => {
        return run(async () => {
            const payment = await api.markAllPaid();
            for (const job of jobs.value) {
                if (job.payment_id === null) {
                    job.payment_id = payment.id;
                }
            }
            payments.value.unshift(payment);
            successMessage.value = `${jobCount(count)} marked as paid.`;
        }, 'Sorry, the jobs could not be marked as paid. Please try again.');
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
            successMessage.value = 'Payment undone. The jobs are unpaid again.';
        }, 'Sorry, the payment could not be undone. Please try again.');
    });
}

function removeJob(job) {
    withBusy(() => {
        return run(async () => {
            await api.deleteJob(job.id);
            jobs.value = jobs.value.filter(j => j.id !== job.id);
        }, 'Sorry, the entry could not be deleted. Please try again.');
    });
}
</script>
