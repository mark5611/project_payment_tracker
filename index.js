const $ = id => document.getElementById(id);
const taskName = $('taskName'), dateInput = $('completionDate'),
      priceInput = $('price'), qtyInput = $('quantity'),
      quickBox = $('quickPrices');

let setPrice = null;
let savedPrices = [];
try { savedPrices = JSON.parse(localStorage.getItem('quickPrices')) || []; } catch (e) {}

function renderQuickPrices() {
    quickBox.innerHTML = '';
    quickBox.hidden = savedPrices.length === 0;
    savedPrices.forEach(p => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.textContent = p.toFixed(2);
        btn.addEventListener('click', () => {
            priceInput.value = p.toFixed(2);
            setPrice = p;
            updateSummary();
        });
        quickBox.appendChild(btn);
    });
}

function submitPrice() {
    const p = parseFloat(priceInput.value);
    if (isNaN(p) || p < 0) return;
    setPrice = p;
    if (!savedPrices.includes(p)) {
        savedPrices.push(p);
        try { localStorage.setItem('quickPrices', JSON.stringify(savedPrices)); } catch (e) {}
    }
    renderQuickPrices();
    updateSummary();
}

function updateSummary() {
    $('sumTask').textContent = taskName.value.trim() || '—';
    $('sumDate').textContent = dateInput.value || '—';
    $('sumPrice').textContent = setPrice !== null ? setPrice.toFixed(2) : '—';
    $('sumQty').textContent = qtyInput.value || '—';
}

$('submitPrice').addEventListener('click', submitPrice);
priceInput.addEventListener('keydown', e => { if (e.key === 'Enter') submitPrice(); });
[taskName, dateInput, qtyInput].forEach(el => el.addEventListener('input', updateSummary));

renderQuickPrices();
updateSummary();
