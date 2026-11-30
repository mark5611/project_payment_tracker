<template>
    <button
        type="button"
        v-if="asking"
        class="btn btn-sm btn-danger text-nowrap"
        :disabled="disabled"
        @click="confirm"
        @blur="reset"
        ref="confirmEl"
    >
        {{ $t('common.confirm') }}
    </button>
    <button
        type="button"
        v-else
        :class="buttonClass"
        :title="title"
        :aria-label="title"
        :disabled="disabled"
        @click="ask"
    >
        <slot></slot>
    </button>
</template>

<script setup>
// Two-step button: the first click turns it into "Confirm action?", the second click runs it.
// It goes back to normal after a few seconds, or when the user clicks elsewhere.
import { nextTick, onBeforeUnmount, ref } from 'vue';

defineProps({
    buttonClass: { type: String, default: 'btn btn-sm btn-outline-secondary' },
    title: { type: String, default: undefined },
    disabled: { type: Boolean, default: false },
});
const emit = defineEmits(['confirm']);

const RESET_AFTER_MS = 4000;

const asking = ref(false);
const confirmEl = ref(null);
let timer = null;

async function ask() {
    asking.value = true;
    clearTimeout(timer);
    timer = setTimeout(reset, RESET_AFTER_MS);
    await nextTick();
    confirmEl.value?.focus();
}

function confirm() {
    reset();
    emit('confirm');
}

function reset() {
    clearTimeout(timer);
    asking.value = false;
}

onBeforeUnmount(() => {
    clearTimeout(timer);
});
</script>
