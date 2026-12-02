<template>
    <Teleport to="body">
        <div class="modal d-block" tabindex="-1" role="dialog" aria-modal="true" aria-labelledby="editJobTitle">
            <div class="modal-dialog modal-lg modal-dialog-scrollable">
                <div class="modal-content">
                    <div class="modal-header">
                        <h2 class="modal-title h5" id="editJobTitle">{{ $t('entry.editTitle') }}</h2>
                        <button type="button" class="btn-close" :aria-label="$t('common.close')" @click="close"></button>
                    </div>
                    <div class="modal-body">
                        <div class="alert alert-danger" role="alert" v-if="error">{{ error }}</div>
                        <NewEntry :job="job" @saved="close" @cancel="close" />
                    </div>
                </div>
            </div>
        </div>
        <div class="modal-backdrop show"></div>
    </Teleport>
</template>

<script setup>
// Editing one of the worker's own unpaid entries. While this is open the server is told every few seconds,
// so the admin can't mark the worker as paid in the middle of the edit.
import { onBeforeUnmount, onMounted } from 'vue';
import { api } from '../api.js';
import { t } from '../i18n.js';
import { error } from '../store.js';
import NewEntry from './NewEntry.vue';

const props = defineProps({
    job: { type: Object, required: true },
});
const emit = defineEmits(['close']);

// The server forgets an edit after 60 seconds without news
const HEARTBEAT_MS = 20_000;
let timer = null;

async function heartbeat() {
    try {
        await api.startEditing(props.job.id);
    }
    catch (e) {
        if (e.status === 409) {
            // Already paid: it can't be edited any more
            error.value = t('entry.paidMeanwhile');
            close();
        }
        else {
            // The save checks again, so a missed heartbeat isn't shown
            console.error(e);
        }
    }
}

function close() {
    emit('close');
}

function onKeydown(e) {
    if (e.key === 'Escape') {
        close();
    }
}

onMounted(() => {
    error.value = '';
    document.body.classList.add('modal-open'); // stops the page behind from scrolling
    document.addEventListener('keydown', onKeydown);
    heartbeat();
    timer = setInterval(heartbeat, HEARTBEAT_MS);
});

onBeforeUnmount(() => {
    clearInterval(timer);
    document.body.classList.remove('modal-open');
    document.removeEventListener('keydown', onKeydown);
    api.stopEditing(props.job.id).catch(e => {
        console.error(e);
    });
});
</script>
