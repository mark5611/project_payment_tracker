<template>
    <!-- Outside the work area: top right corner of the window on desktop, top of the page on small screens -->
    <PreferencesBar class="preferences-bar" />

    <main class="container py-4">
        <EmailLinkNotice />

        <div class="text-center py-5" v-if="checkingLogin">
            <span class="spinner-border" role="status" :aria-label="$t('app.loading')"></span>
        </div>

        <template v-else-if="!currentUser">
            <div class="alert alert-danger" role="alert" v-if="error">{{ error }}</div>
            <LoginPage />
        </template>

        <template v-else>
            <div class="d-flex flex-wrap align-items-end gap-3 border-bottom mb-4">
                <ul class="nav nav-tabs border-bottom-0 flex-grow-1">
                    <li class="nav-item" v-for="tab in visibleTabs" :key="tab.id">
                        <button type="button" class="nav-link" :class="{ active: activeTab === tab.id }" @click="activeTab = tab.id">
                            {{ $t(tab.label) }}
                            <span class="badge rounded-pill text-bg-warning ms-1" v-if="tab.id === 'completed' && unpaidCount">
                                {{ unpaidCount }}
                            </span>
                            <span class="badge rounded-pill text-bg-warning ms-1" v-if="tab.id === 'companies' && inviteCount" :title="$t('companies.invitesWaiting', inviteCount)">
                                {{ inviteCount }}
                            </span>
                        </button>
                    </li>
                </ul>
                <div class="d-flex flex-wrap align-items-center gap-3 pb-2">
                    <div class="text-end lh-sm">
                        <div class="fw-semibold">{{ currentUser.username }}</div>
                        <small class="text-body-secondary">
                            <template v-if="isAdmin">{{ currentUser.company_name }} · {{ $t('app.admin') }}</template>
                            <template v-else>{{ $t('app.worker') }}</template>
                        </small>
                    </div>
                    <button type="button" class="btn btn-sm btn-outline-secondary" @click="openAccount(false)">{{ $t('account.title') }}</button>
                    <button type="button" class="btn btn-sm btn-outline-secondary" @click="logout">{{ $t('app.logOut') }}</button>
                </div>
            </div>

            <!-- Accounts from before passwords -->
            <div class="alert alert-warning d-flex flex-wrap align-items-center justify-content-between gap-2" role="alert" v-if="!currentUser.has_password">
                <span>{{ $t('password.missing') }}</span>
                <button type="button" class="btn btn-sm btn-warning" @click="openAccount(true)">{{ $t('password.set') }}</button>
            </div>
            <div class="alert alert-danger" role="alert" v-if="error">{{ error }}</div>
            <div class="alert alert-success" role="alert" v-if="successMessage">{{ successMessage }}</div>
            <div class="alert alert-info bg-transparent d-flex align-items-center justify-content-between gap-2 py-2" role="status" v-if="isAdmin && newEntryCount">
                <span>{{ $t('app.newEntries', newEntryCount) }}</span>
                <button type="button" class="btn-close" :aria-label="$t('common.close')" @click="newEntryCount = 0"></button>
            </div>

            <NewEntry v-if="activeTab === 'entry'" />
            <WorkersTab v-else-if="activeTab === 'workers'" />
            <CompaniesTab v-else-if="activeTab === 'companies'" />
            <CompletedJobs v-else :is-admin="isAdmin" />

            <AccountModal v-if="showAccount" :start-with-password="accountStartsWithPassword" @close="showAccount = false" />
        </template>
    </main>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue';
import AccountModal from './components/AccountModal.vue';
import CompaniesTab from './components/CompaniesTab.vue';
import CompletedJobs from './components/CompletedJobs.vue';
import LoginPage from './components/LoginPage.vue';
import NewEntry from './components/NewEntry.vue';
import EmailLinkNotice from './components/EmailLinkNotice.vue';
import PreferencesBar from './components/PreferencesBar.vue';
import WorkersTab from './components/WorkersTab.vue';
import {
    checkingLogin,
    clearMessages,
    companies,
    currentUser,
    error,
    jobs,
    logout,
    newEntryCount,
    restoreLogin,
    successMessage,
} from './store.js';

const TABS = [
    { id: 'entry', label: 'tabs.entry', roles: ['worker'] },
    { id: 'completed', label: 'tabs.completed', roles: ['worker', 'admin'] },
    { id: 'workers', label: 'tabs.workers', roles: ['admin'] },
    { id: 'companies', label: 'tabs.companies', roles: ['worker'] },
];
// Where each role lands after logging in
const HOME_TAB = { worker: 'entry', admin: 'completed' };

const activeTab = ref('entry');
const showAccount = ref(false);
const accountStartsWithPassword = ref(false);

function openAccount(withPassword) {
    accountStartsWithPassword.value = withPassword;
    showAccount.value = true;
}

const isAdmin = computed(() => {
    return currentUser.value?.role === 'admin';
});

const visibleTabs = computed(() => {
    const role = currentUser.value?.role;
    return TABS.filter(tab => tab.roles.includes(role));
});

// Workers: invites waiting for an answer (a reminder shows the same way)
const inviteCount = computed(() => {
    return companies.value.filter(c => c.status === 'invited').length;
});

const unpaidCount = computed(() => {
    return jobs.value.filter(job => job.payment_id === null).length;
});

// Each login starts on that role's home tab
watch(() => currentUser.value?.id, () => {
    showAccount.value = false;
    if (currentUser.value) {
        activeTab.value = HOME_TAB[currentUser.value.role];
    }
}, { immediate: true });

// Switching tabs clears the old messages
watch(activeTab, () => {
    clearMessages();
});

onMounted(() => {
    restoreLogin();
});
</script>
