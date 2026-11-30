<template>
    <!-- Circle and cross in one SVG, so they are always drawn together and the cross stays centered -->
    <span class="remove" role="button" :title="label" :aria-label="label">
        <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">
            <circle class="remove-bg" cx="8" cy="8" r="8" />
            <line class="remove-x" x1="4.75" y1="4.75" x2="11.25" y2="11.25" />
            <line class="remove-x" x1="11.25" y1="4.75" x2="4.75" y2="11.25" />
        </svg>
    </span>
</template>

<script setup>
defineProps({
    label: { type: String, required: true },
});
</script>
