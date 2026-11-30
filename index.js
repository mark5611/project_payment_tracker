const $ = id => document.getElementById(id);
const taskName = $('taskName'), dateInput = $('completionDate'),
      priceInput = $('price'), qtyInput = $('quantity'),
      currencySelect = $('currency'), quickBox = $('quickPrices');

const CURRENCIES = ['Ft', '€', '$'];

function load(key, fallback) {
    try {
        const v = JSON.parse(localStorage.getItem(key));
        return v ?? fallback;
    }
    catch (e) {
        return fallback;
    }
}

function save(key, value) {
    try {
        localStorage.setItem(key, JSON.stringify(value));
    }
    catch (e) {
    }
}

// Last used currency becomes the default
const lastCurrency = load('lastCurrency', 'Ft');
if (CURRENCIES.includes(lastCurrency)) {
    currencySelect.value = lastCurrency;
}

let setPrice = null; // { amount, currency }
// Saved quick prices: [{ amount, currency }]; older plain numbers are migrated
let savedPrices = load('quickPrices', []).map(p => {
    if (typeof p === 'number') {
        return { amount: p, currency: currencySelect.value };
    }
    return p;
});

function formatPrice({ amount, currency }) {
    return `${amount.toFixed(2)} ${currency}`;
}

function rememberCurrency(currency) {
    currencySelect.value = currency;
    save('lastCurrency', currency);
}

function renderQuickPrices() {
    quickBox.innerHTML = '';
    quickBox.hidden = savedPrices.length === 0;
    savedPrices.forEach((p, i) => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.append(formatPrice(p));
        btn.addEventListener('click', () => {
            priceInput.value = p.amount.toFixed(2);
            rememberCurrency(p.currency);
            setPrice = { ...p };
            updateSummary();
        });

        const remove = document.createElement('span');
        remove.className = 'remove';
        remove.textContent = '×';
        remove.title = 'Remove';
        remove.addEventListener('click', e => {
            e.stopPropagation();
            savedPrices.splice(i, 1);
            save('quickPrices', savedPrices);
            renderQuickPrices();
        });
        btn.appendChild(remove);

        quickBox.appendChild(btn);
    });
}

function submitPrice() {
    const amount = parseFloat(priceInput.value);
    if (isNaN(amount) || amount < 0) {
        return;
    }
    const currency = currencySelect.value;
    setPrice = { amount, currency };
    rememberCurrency(currency);
    if (!savedPrices.some(p => p.amount === amount && p.currency === currency)) {
        savedPrices.push({ amount, currency });
        save('quickPrices', savedPrices);
    }
    renderQuickPrices();
    updateSummary();
}

function updateSummary() {
    $('sumTask').textContent = taskName.value.trim() || '—';
    $('sumDate').textContent = dateInput.value || '—';
    $('sumPrice').textContent = setPrice ? formatPrice(setPrice) : '—';
    $('sumQty').textContent = qtyInput.value || '—';

    const qty = parseInt(qtyInput.value, 10);
    if (setPrice && qty > 0) {
        $('totalSum').textContent = formatPrice({ amount: setPrice.amount * qty, currency: setPrice.currency });
    }
    else {
        $('totalSum').textContent = '—';
    }
}

$('submitPrice').addEventListener('click', submitPrice);
priceInput.addEventListener('keydown', e => {
    if (e.key === 'Enter') {
        submitPrice();
    }
});
currencySelect.addEventListener('change', () => {
    save('lastCurrency', currencySelect.value);
});
[taskName, dateInput, qtyInput].forEach(el => {
    el.addEventListener('input', updateSummary);
});

renderQuickPrices();
updateSummary();
