<template>
    <Teleport to="body">
        <div class="modal d-block" tabindex="-1" role="dialog" aria-modal="true" aria-labelledby="jobDetailsTitle" @click.self="close">
            <div class="modal-dialog modal-dialog-centered modal-dialog-scrollable">
                <div class="modal-content">
                    <div class="modal-header">
                        <h2 class="modal-title h5" id="jobDetailsTitle">{{ job.task_name }}</h2>
                        <button type="button" class="btn-close" :aria-label="$t('common.close')" @click="close" ref="closeEl"></button>
                    </div>
                    <div class="modal-body">
                        <dl class="row mb-0">
                            <dt class="col-5 fw-normal text-body-secondary">{{ $t('modal.status') }}</dt>
                            <dd class="col-7">
                                <span class="badge text-bg-success" v-if="payment">{{ $t('common.paidOn', { date: formatDateTime(payment.paid_at) }) }}</span>
                                <span class="badge text-bg-warning" v-else>{{ $t('common.unpaid') }}</span>
                            </dd>
                            <template v-if="showWorker">
                                <dt class="col-5 fw-normal text-body-secondary">{{ $t('modal.worker') }}</dt>
                                <dd class="col-7">{{ job.worker_name }}</dd>
                            </template>
                            <dt class="col-5 fw-normal text-body-secondary">{{ $t('common.completionDate') }}</dt>
                            <dd class="col-7">{{ job.completion_date }}</dd>
                            <dt class="col-5 fw-normal text-body-secondary">{{ $t('common.price') }}</dt>
                            <dd class="col-7">{{ formatPrice(job.unit_price, job.currency) }}</dd>
                            <dt class="col-5 fw-normal text-body-secondary">{{ $t('common.quantity') }}</dt>
                            <dd class="col-7">{{ job.quantity }}</dd>
                            <dt class="col-5 fw-normal text-body-secondary">{{ $t('common.total') }}</dt>
                            <dd class="col-7 fw-bold">{{ formatPrice(job.total, job.currency) }}</dd>
                        </dl>

                        <h3 class="h6 mt-3">{{ $t('common.customDetails') }}</h3>
                        <p class="text-body-secondary mb-0" v-if="!job.details.length">{{ $t('modal.noDetails') }}</p>
                        <div class="row g-2" v-else>
                            <div class="col-sm-6" v-for="(detail, i) in job.details" :key="i">
                                <div class="card h-100">
                                    <div class="card-body py-2 px-3">
                                        <div class="small text-body-secondary">{{ detail.label }}</div>
                                        <div class="detail-value">{{ detail.value || '—' }}</div>
                                    </div>
                                </div>
                            </div>
                        </div>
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
import { onBeforeUnmount, onMounted, ref } from 'vue';
import { formatDateTime, formatPrice } from '../store.js';

defineProps({
    job: { type: Object, required: true },
    payment: { type: Object, default: null },
    showWorker: { type: Boolean, default: false },
});
const emit = defineEmits(['close']);

const closeEl = ref(null);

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
    closeEl.value?.focus();
});

onBeforeUnmount(() => {
    document.body.classList.remove('modal-open');
    document.removeEventListener('keydown', onKeydown);
});
</script>
