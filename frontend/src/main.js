import { createApp } from 'vue';
import 'bootstrap/dist/css/bootstrap.min.css';
import './theme.js';
import { i18n } from './i18n.js';
import App from './App.vue';
import '@fontsource/outfit/500.css';
import './styles/css.css';

createApp(App).use(i18n).mount('#app');
