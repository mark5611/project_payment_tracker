<template>
    <div>
        <!-- Unpaid jobs: everything completed since the last payment -->
        <section class="card mb-4">
            <div class="card-header d-flex flex-wrap justify-content-between align-items-center gap-2">
                <div class="d-flex align-items-center gap-2">
                    <span class="badge text-bg-warning">Unpaid</span>
                    <span class="text-body-secondary">{{ jobCount(unpaidJobs.length) }}</span>
                </div>
                <div class="d-flex align-items-center gap-3">
                    <span class="fw-bold">{{ formatTotals(unpaidJobs) }}</span>
                    <button
                        type="button"
                        class="btn btn-success btn-sm"
                        v-if="isAdmin"
                        :disabled="!unpaidJobs.length || busy"
                        @click="markAllPaid"
                    >
                        Mark as paid
                    </button>
                </div>
            </div>
            <p class="card-body text-body-secondary mb-0" v-if="!unpaidJobs.length">No unpaid jobs.</p>
            <ul class="list-group list-group-flush" v-else>
                <li class="list-group-item d-flex justify-content-between align-items-center gap-2" v-for="job in unpaidJobs" :key="job.id">
                    <JobLine :job="job" />
                    <div class="d-flex align-items-center gap-3">
                        <span class="fw-semibold text-nowrap">{{ formatPrice(job.total, job.currency) }}</span>
                        <button
                            type="button"
                            class="btn-close"
                            title="Delete"
                            aria-label="Delete"
                            v-if="!isAdmin"
                            :disabled="busy"
                            @click="removeJob(job)"
                        ></button>
                    </div>
                </li>
            </ul>
        </section>

        <!-- Paid batches, newest first, each collapsed into one row -->
        <h2 class="h6 text-body-secondary mb-2" v-if="paidBatches.length">Paid</h2>
        <div class="list-group">
            <div class="list-group-item p-0" v-for="batch in paidBatches" :key="batch.payment.id">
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
                    </span>
                    <span class="fw-bold">{{ formatTotals(batch.jobs) }}</span>
                </button>
                <div class="border-top" v-if="isOpen(batch.payment.id)">
                    <ul class="list-group list-group-flush">
                        <li class="list-group-item d-flex justify-content-between align-items-center gap-2 ps-5" v-for="job in batch.jobs" :key="job.id">
                            <JobLine :job="job" />
                            <span class="text-nowrap">{{ formatPrice(job.total, job.currency) }}</span>
                        </li>
                    </ul>
                    <div class="px-3 py-2 border-top text-end" v-if="isAdmin">
                        <button type="button" class="btn btn-outline-danger btn-sm" :disabled="busy" @click="undoPayment(batch)">
                            Undo payment
                        </button>
                    </div>
                </div>
            </div>
        </div>
    </div>
</template>

<script setup>
import { computed, h, ref } from 'vue';
import { api } from '../api.js';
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
            `${props.job.completion_date} · ${props.job.quantity} × ${formatPrice(props.job.unit_price, props.job.currency)}`),
    ]);
};
JobLine.props = ['job'];

const busy = ref(false);
const openIds = ref(new Set());

const unpaidJobs = computed(() => {
    return jobs.value.filter(job => job.payment_id === null);
});

const paidBatches = computed(() => {
    return payments.value.map(payment => {
        return { payment, jobs: jobs.value.filter(job => job.payment_id === payment.id) };
    });
});

function jobCount(n) {
    return n === 1 ? '1 job' : `${n} jobs`;
}

function isOpen(id) {
    return openIds.value.has(id);
}

function toggle(id) {
    const next = new Set(openIds.value);
    if (next.has(id)) {
        next.delete(id);
    }
    else {
        next.add(id);
    }
    openIds.value = next;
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
    if (!window.confirm(`Mark ${jobCount(count)} (${formatTotals(unpaidJobs.value)}) as paid?`)) {
        return;
    }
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
    if (!window.confirm(`Undo the payment from ${formatDateTime(batch.payment.paid_at)}? Its ${jobCount(batch.jobs.length)} will become unpaid again.`)) {
        return;
    }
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
    if (!window.confirm(`Delete "${job.task_name}"?`)) {
        return;
    }
    withBusy(() => {
        return run(async () => {
            await api.deleteJob(job.id);
            jobs.value = jobs.value.filter(j => j.id !== job.id);
        }, 'Sorry, the entry could not be deleted. Please try again.');
    });
}
</script>
