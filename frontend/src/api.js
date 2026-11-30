async function request(method, url, body) {
    const options = { method, headers: {} };
    if (body !== undefined) {
        options.headers['Content-Type'] = 'application/json';
        options.body = JSON.stringify(body);
    }

    const res = await fetch(url, options);
    if (!res.ok) {
        let detail = res.statusText;
        try {
            const data = await res.json();
            detail = JSON.stringify(data.detail ?? data);
        }
        catch (e) {
        }
        throw new Error(`${method} ${url} failed: ${detail}`);
    }

    if (res.status === 204) {
        return null;
    }
    return res.json();
}

export const api = {
    listJobs() {
        return request('GET', '/api/jobs');
    },
    createJob(job) {
        return request('POST', '/api/jobs', job);
    },
    deleteJob(id) {
        return request('DELETE', `/api/jobs/${id}`);
    },
    listQuickPrices() {
        return request('GET', '/api/quick-prices');
    },
    addQuickPrice(price) {
        return request('POST', '/api/quick-prices', price);
    },
    deleteQuickPrice(id) {
        return request('DELETE', `/api/quick-prices/${id}`);
    },
    listSavedDetails() {
        return request('GET', '/api/saved-details');
    },
    addSavedDetail(detail) {
        return request('POST', '/api/saved-details', detail);
    },
    deleteSavedDetail(id) {
        return request('DELETE', `/api/saved-details/${id}`);
    },
    listPayments() {
        return request('GET', '/api/payments');
    },
    markAllPaid() {
        return request('POST', '/api/payments');
    },
    undoPayment(id) {
        return request('DELETE', `/api/payments/${id}`);
    },
};
