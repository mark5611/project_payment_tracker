// Calls to the FastAPI backend. Every call after login sends the sign-in token.

const TOKEN_KEY = 'authToken';

// Kept in memory too, in case localStorage is unavailable
let token = readToken();
let onUnauthorized = () => {};

function readToken() {
    try {
        return localStorage.getItem(TOKEN_KEY);
    }
    catch (e) {
        return null;
    }
}

// Read from localStorage each time: the token is rotated on every app load,
// so another open tab may have replaced it since this tab started
export function getToken() {
    const stored = readToken();
    if (stored !== null) {
        token = stored;
    }
    return token;
}

export function setToken(value) {
    token = value;
    try {
        if (value) {
            localStorage.setItem(TOKEN_KEY, value);
        }
        else {
            localStorage.removeItem(TOKEN_KEY);
        }
    }
    catch (e) {
    }
}

// Called when the server says the token is no longer valid (e.g. logged out elsewhere)
export function setUnauthorizedHandler(handler) {
    onUnauthorized = handler;
}

export class ApiError extends Error {
    constructor(method, url, status, detail) {
        super(`${method} ${url} failed (${status}): ${detail}`);
        this.status = status;
        this.detail = detail;
    }
}

async function request(method, url, body) {
    const options = { method, headers: {} };
    const token = getToken();
    if (token) {
        options.headers['Authorization'] = `Bearer ${token}`;
    }
    if (body !== undefined) {
        options.headers['Content-Type'] = 'application/json';
        options.body = JSON.stringify(body);
    }

    const res = await fetch(url, options);
    if (!res.ok) {
        let detail = res.statusText;
        try {
            const data = await res.json();
            detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail ?? data);
        }
        catch (e) {
        }
        if (res.status === 401 && token) {
            onUnauthorized();
        }
        throw new ApiError(method, url, res.status, detail);
    }

    if (res.status === 204) {
        return null;
    }
    return res.json();
}

export const api = {
    register(data) {
        return request('POST', '/api/auth/register', data);
    },
    registerWorker(data) {
        return request('POST', '/api/auth/register-worker', data);
    },
    forgotPassword(username) {
        return request('POST', '/api/auth/forgot', { username });
    },
    resetPassword(token, password) {
        return request('POST', '/api/auth/reset', { token, password });
    },
    login(data) {
        return request('POST', '/api/auth/login', data);
    },
    me() {
        return request('GET', '/api/auth/me');
    },
    refresh() {
        return request('POST', '/api/auth/refresh');
    },
    changePassword(data) {
        return request('POST', '/api/auth/password', data);
    },
    updateAccount(data) {
        return request('PATCH', '/api/account', data);
    },
    changeEmail(email) {
        return request('POST', '/api/account/email', { email });
    },
    resendEmail() {
        return request('POST', '/api/account/email/resend');
    },
    verifyEmail(token) {
        return request('POST', '/api/account/verify-email', { token });
    },
    unsubscribe(token) {
        return request('POST', '/api/unsubscribe', { token });
    },
    logout() {
        return request('POST', '/api/auth/logout');
    },
    listWorkers() {
        return request('GET', '/api/workers');
    },
    // Admins: up to 5 worker accounts whose username contains the text
    searchUsers(text) {
        return request('GET', `/api/users/search?q=${encodeURIComponent(text)}`);
    },
    inviteWorker(username) {
        return request('POST', '/api/workers/invite', { username });
    },
    remindWorker(id) {
        return request('POST', `/api/workers/${id}/remind`);
    },
    cancelInvite(id) {
        return request('POST', `/api/workers/${id}/cancel-invite`);
    },
    removeWorker(id) {
        return request('POST', `/api/workers/${id}/remove`);
    },
    // Workers: their invites and companies
    listCompanies() {
        return request('GET', '/api/companies');
    },
    acceptInvite(companyId) {
        return request('POST', `/api/companies/${companyId}/accept`);
    },
    refuseInvite(companyId, block) {
        return request('POST', `/api/companies/${companyId}/refuse${block ? '?block=true' : ''}`);
    },
    leaveCompany(companyId) {
        return request('POST', `/api/companies/${companyId}/leave`);
    },
    unblockCompany(companyId) {
        return request('POST', `/api/companies/${companyId}/unblock`);
    },
    listJobs() {
        return request('GET', '/api/jobs');
    },
    createJob(job) {
        return request('POST', '/api/jobs', job);
    },
    deleteJob(id) {
        return request('DELETE', `/api/jobs/${id}`);
    },
    updateJob(id, job) {
        return request('PUT', `/api/jobs/${id}`, job);
    },
    // Tells the server an edit form is open (and still open), so the entry can't be paid meanwhile
    startEditing(id) {
        return request('POST', `/api/jobs/${id}/editing`);
    },
    stopEditing(id) {
        return request('DELETE', `/api/jobs/${id}/editing`);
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
    // expectedJobs: the unpaid jobs the admin saw ({ id: revision }); the server pays nothing if that's out of date
    markWorkerPaid(workerId, expectedJobs) {
        return request('POST', '/api/payments', {
            worker_id: workerId,
            expected_count: Object.keys(expectedJobs).length,
            expected_jobs: expectedJobs,
        });
    },
    changes() {
        return request('GET', '/api/changes');
    },
    undoPayment(id) {
        return request('DELETE', `/api/payments/${id}`);
    },
};
