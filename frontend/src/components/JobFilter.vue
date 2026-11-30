<template>
    <section class="card mb-4">
        <div class="card-header d-flex flex-wrap justify-content-between align-items-center gap-2">
            <button type="button" class="btn btn-link p-0 text-decoration-none d-flex align-items-center gap-2" @click="open = !open">
                <span class="chevron" :class="{ open }"></span>
                Filter
                <span class="badge rounded-pill text-bg-primary" v-if="activeCount">{{ activeCount }} active</span>
            </button>
            <div class="d-flex align-items-center gap-3">
                <div class="btn-group btn-group-sm" role="group" aria-label="Show results as">
                    <input type="radio" class="btn-check" id="modeGroup" value="group" v-model="filter.mode">
                    <label class="btn btn-outline-secondary" for="modeGroup">Job groups</label>
                    <input type="radio" class="btn-check" id="modeIndividual" value="individual" v-model="filter.mode">
                    <label class="btn btn-outline-secondary" for="modeIndividual">Individual jobs</label>
                </div>
                <button type="button" class="btn btn-sm btn-outline-secondary" v-if="activeCount" @click="clear">Clear</button>
            </div>
        </div>
        <div class="card-body" v-if="open">
            <div class="row g-3">
                <div class="col-md-12" v-if="workers.length">
                    <label for="filterWorker" class="form-label">Worker</label>
                    <select id="filterWorker" class="form-select" v-model="filter.workerId">
                        <option value="">Every worker</option>
                        <option v-for="w in workers" :key="w.id" :value="String(w.id)">{{ w.username }}{{ w.active ? '' : ' (removed)' }}</option>
                    </select>
                </div>
                <div class="col-md-8">
                    <label for="filterName" class="form-label">Name</label>
                    <input type="search" id="filterName" class="form-control" placeholder="Task name contains…" v-model="filter.name">
                </div>
                <div class="col-md-4">
                    <label for="filterStatus" class="form-label">Status</label>
                    <select id="filterStatus" class="form-select" v-model="filter.status">
                        <option value="all">Paid and unpaid</option>
                        <option value="unpaid">Unpaid</option>
                        <option value="paid">Paid</option>
                    </select>
                </div>
                <div class="col-md-6">
                    <label class="form-label" for="completedFrom">Completion date</label>
                    <div class="input-group">
                        <input type="date" id="completedFrom" class="form-control" aria-label="Completed from" v-model="filter.completedFrom">
                        <span class="input-group-text">to</span>
                        <input type="date" class="form-control" aria-label="Completed to" v-model="filter.completedTo">
                    </div>
                </div>
                <div class="col-md-6">
                    <label class="form-label" for="paidFrom">Payment date</label>
                    <div class="input-group">
                        <input type="date" id="paidFrom" class="form-control" aria-label="Paid from" v-model="filter.paidFrom">
                        <span class="input-group-text">to</span>
                        <input type="date" class="form-control" aria-label="Paid to" v-model="filter.paidTo">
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
});
const open = ref(false);

// Number of filled-in conditions (the group/individual switch doesn't count)
const activeCount = computed(() => {
    const f = filter.value;
    let count = 0;
    if (f.workerId !== '') {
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
