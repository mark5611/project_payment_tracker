// Filtering rules for the Completed Jobs tab

export function emptyFilter() {
    return {
        mode: 'group', // 'group' or 'individual'
        workerId: '', // admin only; '' = every worker
        companyId: '', // worker only; '' = every company
        name: '',
        status: 'all', // 'all', 'paid' or 'unpaid'
        completedFrom: '',
        completedTo: '',
        paidFrom: '',
        paidTo: '',
    };
}

export function isFilterActive(f) {
    return f.workerId !== '' || f.companyId !== '' || f.name.trim() !== '' || f.status !== 'all' || f.completedFrom !== '' || f.completedTo !== ''
        || f.paidFrom !== '' || f.paidTo !== '';
}

// "2026-11-30T20:15:12Z" -> "2026-11-30" in the user's own time zone
export function localDate(iso) {
    const d = new Date(iso);
    const month = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    return `${d.getFullYear()}-${month}-${day}`;
}

// Dates are YYYY-MM-DD strings, so they compare correctly as text. Empty means no limit.
function inRange(value, from, to) {
    if (from && value < from) {
        return false;
    }
    if (to && value > to) {
        return false;
    }
    return true;
}

// payment is the job's payment ({ id, paid_at }) or null when unpaid
export function jobMatches(job, payment, f) {
    if (f.workerId !== '' && job.worker_id !== Number(f.workerId)) {
        return false;
    }
    if (f.companyId !== '' && job.company_id !== Number(f.companyId)) {
        return false;
    }
    const name = f.name.trim().toLowerCase();
    if (name && !job.task_name.toLowerCase().includes(name)) {
        return false;
    }
    if (!inRange(job.completion_date, f.completedFrom, f.completedTo)) {
        return false;
    }
    if (f.status === 'paid' && !payment) {
        return false;
    }
    if (f.status === 'unpaid' && payment) {
        return false;
    }
    if (f.paidFrom || f.paidTo) {
        // A payment date filter only makes sense for paid jobs
        if (!payment) {
            return false;
        }
        if (!inRange(localDate(payment.paid_at), f.paidFrom, f.paidTo)) {
            return false;
        }
    }
    return true;
}
