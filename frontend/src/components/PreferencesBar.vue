<template>
    <div class="d-flex align-items-center gap-2">
        <select
            id="language"
            class="form-select form-select-sm w-auto"
            :aria-label="$t('app.language')"
            :title="$t('app.language')"
            :value="locale"
            @change="changeLanguage($event.target.value)"
        >
            <option v-for="lang in LANGUAGES" :key="lang.code" :value="lang.code">{{ lang.label }}</option>
        </select>

        <button
            type="button"
            id="themeToggle"
            class="btn btn-sm btn-outline-secondary d-inline-flex align-items-center"
            :title="toggleLabel"
            :aria-label="toggleLabel"
            @click="toggleTheme"
        >
            <!-- Shows the mode you will switch to: a sun in dark mode, a moon in light mode -->
            <svg v-if="theme === 'dark'" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">
                <circle cx="8" cy="8" r="3" fill="currentColor" />
                <g stroke="currentColor" stroke-width="1.5" stroke-linecap="round">
                    <line x1="8" y1="1" x2="8" y2="2.5" />
                    <line x1="8" y1="13.5" x2="8" y2="15" />
                    <line x1="1" y1="8" x2="2.5" y2="8" />
                    <line x1="13.5" y1="8" x2="15" y2="8" />
                    <line x1="3.05" y1="3.05" x2="4.1" y2="4.1" />
                    <line x1="11.9" y1="11.9" x2="12.95" y2="12.95" />
                    <line x1="3.05" y1="12.95" x2="4.1" y2="11.9" />
                    <line x1="11.9" y1="4.1" x2="12.95" y2="3.05" />
                </g>
            </svg>
            <svg v-else viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">
                <path fill="currentColor" d="M6 1.2a6.8 6.8 0 1 0 8.8 8.8A5.6 5.6 0 0 1 6 1.2z" />
            </svg>
        </button>
    </div>
</template>

<script setup>
import { computed } from 'vue';
import { useI18n } from 'vue-i18n';
import { LANGUAGES, setLanguage } from '../i18n.js';
import { clearMessages, syncLanguage } from '../store.js';
import { theme, toggleTheme } from '../theme.js';

const { locale, t } = useI18n({ useScope: 'global' });

const toggleLabel = computed(() => {
    return theme.value === 'dark' ? t('app.lightMode') : t('app.darkMode');
});

function changeLanguage(code) {
    setLanguage(code);
    // Saved to the account too, so emails come in this language
    syncLanguage();
    // Messages already on screen were written in the old language
    clearMessages();
}
</script>
