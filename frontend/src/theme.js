// Light/dark mode, saved in the browser. Dark is the default (the original design).
import { ref } from 'vue';

const STORAGE_KEY = 'theme';

function savedTheme() {
    try {
        const value = localStorage.getItem(STORAGE_KEY);
        if (value === 'light' || value === 'dark') {
            return value;
        }
    }
    catch (e) {
    }
    return 'dark';
}

export const theme = ref(savedTheme());

function apply(value) {
    document.documentElement.setAttribute('data-bs-theme', value);
}

export function setTheme(value) {
    theme.value = value;
    apply(value);
    try {
        localStorage.setItem(STORAGE_KEY, value);
    }
    catch (e) {
    }
}

export function toggleTheme() {
    setTheme(theme.value === 'dark' ? 'light' : 'dark');
}

// Applied as soon as this module loads, before the app is drawn, so there is no flash
apply(theme.value);
