<template>
    <section class="card mb-4">
        <div class="card-header d-flex flex-wrap justify-content-between align-items-center gap-2">
            <button type="button" class="btn btn-link p-0 text-decoration-none d-flex align-items-center gap-2" @click="open = !open">
                <span class="chevron" :class="{ open }"></span>
                {{ $t('filter.title') }}
                <span class="badge rounded-pill text-bg-primary" v-if="activeCount">{{ $t('filter.active', { n: activeCount }) }}</span>
            </button>
            <div class="d-flex align-items-center gap-3">
                <div class="btn-group btn-group-sm" role="group" :aria-label="$t('filter.showAs')">
                    <input type="radio" class="btn-check" id="modeGroup" value="group" v-model="filter.mode">
                    <label class="btn btn-outline-secondary" for="modeGroup">{{ $t('filter.groups') }}</label>
                    <input type="radio" class="btn-check" id="modeIndividual" value="individual" v-model="filter.mode">
                    <label class="btn btn-outline-secondary" for="modeIndividual">{{ $t('filter.individual') }}</label>
                </div>
                <button type="button" class="btn btn-sm btn-outline-secondary" v-if="activeCount" @click="clear">{{ $t('filter.clear') }}</button>
            </div>
        </div>
        <div class="card-body" v-if="open">
            <div class="row g-3">
                <div class="col-md-12" v-if="workers.length">
                    <label for="filterWorker" class="form-label">{{ $t('filter.worker') }}</label>
                    <select id="filterWorker" class="form-select" v-model="filter.workerId">
                        <option value="">{{ $t('filter.everyWorker') }}</option>
                        <option v-for="w in workers" :key="w.id" :value="String(w.id)">{{ w.username }}{{ w.status === 'active' ? '' : $t('filter.removedSuffix') }}</option>
                    </select>
                </div>
                <div class="col-md-12" v-if="companies.length > 1">
                    <label for="filterCompany" class="form-label">{{ $t('filter.company') }}</label>
                    <select id="filterCompany" class="form-select" v-model="filter.companyId">
                        <option value="">{{ $t('filter.everyCompany') }}</option>
                        <option v-for="c in companies" :key="c.company_id" :value="String(c.company_id)">{{ c.company_name }}</option>
                    </select>
                </div>
                <div class="col-md-8">
                    <label for="filterName" class="form-label">{{ $t('filter.name') }}</label>
                    <input type="search" id="filterName" class="form-control" :placeholder="$t('filter.namePlaceholder')" v-model="filter.name">
                </div>
                <div class="col-md-4">
                    <label for="filterStatus" class="form-label">{{ $t('filter.status') }}</label>
                    <select id="filterStatus" class="form-select" v-model="filter.status">
                        <option value="all">{{ $t('filter.statusAll') }}</option>
                        <option value="unpaid">{{ $t('common.unpaid') }}</option>
                        <option value="paid">{{ $t('common.paid') }}</option>
                    </select>
                </div>
                <div class="col-md-6">
                    <label class="form-label" for="completedFrom">{{ $t('filter.completionDate') }}</label>
                    <div class="input-group">
                        <input type="date" id="completedFrom" class="form-control" :aria-label="$t('filter.completedFrom')" v-model="filter.completedFrom">
                        <span class="input-group-text">{{ $t('filter.to') }}</span>
                        <input type="date" class="form-control" :aria-label="$t('filter.completedTo')" v-model="filter.completedTo">
                    </div>
                </div>
                <div class="col-md-6">
                    <label class="form-label" for="paidFrom">{{ $t('filter.paymentDate') }}</label>
                    <div class="input-group">
                        <input type="date" id="paidFrom" class="form-control" :aria-label="$t('filter.paidFrom')" v-model="filter.paidFrom">
                        <span class="input-group-text">{{ $t('filter.to') }}</span>
                        <input type="date" class="form-control" :aria-label="$t('filter.paidTo')" v-model="filter.paidTo">
                    </div>
                </div>
            </div>
        </div>
    </section>
</template>

<script setup>
import { computed, ref } from 'vue';
import { emptyFilter } from '../filter.js';

const filter = defineModel({ type: Object, required: true });
defineProps({
    // Admin only: lets the admin filter by worker (an empty list hides the field)
    workers: { type: Array, default: () => [] },
    // Worker only: lets a worker filter by company (hidden with one company or fewer)
    companies: { type: Array, default: () => [] },
});
const open = ref(false);

// Number of filled-in conditions (the group/individual switch doesn't count)
const activeCount = computed(() => {
    const f = filter.value;
    let count = 0;
    if (f.workerId !== '') {
        count++;
    }
    if (f.companyId !== '') {
        count++;
    }
    if (f.name.trim() !== '') {
        count++;
    }
    if (f.status !== 'all') {
        count++;
    }
    if (f.completedFrom || f.completedTo) {
        count++;
    }
    if (f.paidFrom || f.paidTo) {
        count++;
    }
    return count;
});

function clear() {
    filter.value = { ...emptyFilter(), mode: filter.value.mode };
}
</script>
