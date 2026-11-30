<template>
    <main class="container py-4">
        <div class="d-flex flex-wrap align-items-end gap-3 border-bottom mb-4">
            <ul class="nav nav-tabs border-bottom-0 flex-grow-1">
                <li class="nav-item" v-for="tab in visibleTabs" :key="tab.id">
                    <button type="button" class="nav-link" :class="{ active: activeTab === tab.id }" @click="activeTab = tab.id">
                        {{ tab.label }}
                        <span class="badge rounded-pill text-bg-warning ms-1" v-if="tab.id === 'completed' && unpaidCount">
                            {{ unpaidCount }}
                        </span>
                    </button>
                </li>
            </ul>
            <div class="d-flex align-items-center gap-2 pb-2">
                <label for="role" class="form-label mb-0 text-body-secondary">Role</label>
                <select id="role" class="form-select form-select-sm w-auto" v-model="role">
                    <option value="worker">Worker</option>
                    <option value="admin">Admin</option>
                </select>
            </div>
        </div>

        <div class="alert alert-danger" role="alert" v-if="error">{{ error }}</div>
        <div class="alert alert-success" role="alert" v-if="successMessage">{{ successMessage }}</div>

        <NewEntry v-if="activeTab === 'entry'" />
        <CompletedJobs v-else :is-admin="role === 'admin'" />
    </main>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue';
import CompletedJobs from './components/CompletedJobs.vue';
import NewEntry from './components/NewEntry.vue';
import { clearMessages, error, jobs, loadAll, loadSetting, saveSetting, successMessage } from './store.js';

const TABS = [
    { id: 'entry', label: 'New Entry', roles: ['worker'] },
    { id: 'completed', label: 'Completed Jobs', roles: ['worker', 'admin'] },
];
// Where each role lands
const HOME_TAB = { worker: 'entry', admin: 'completed' };

const storedRole = loadSetting('role', 'worker');
const role = ref(HOME_TAB[storedRole] ? storedRole : 'worker');
const activeTab = ref(HOME_TAB[role.value]);

const visibleTabs = computed(() => {
    return TABS.filter(tab => tab.roles.includes(role.value));
});

const unpaidCount = computed(() => {
    return jobs.value.filter(job => job.payment_id === null).length;
});

watch(role, value => {
    saveSetting('role', value);
    activeTab.value = HOME_TAB[value];
});

// Switching tabs or roles clears the old messages
watch(activeTab, () => {
    clearMessages();
});

onMounted(() => {
    loadAll();
});
</script>
