const screeningUrl = import.meta.env.VITE_SCREENING_API || 'http://localhost:8000';
const casesUrl = import.meta.env.VITE_CASES_API || 'http://localhost:8001';

async function request(baseUrl, path, options = {}) {
  const response = await fetch(`${baseUrl}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
  });
  const body = await response.json().catch(function emptyBody() { return null; });
  if (!response.ok) {
    const detail = body?.detail;
    throw new Error(typeof detail === 'string' ? detail : `Error HTTP ${response.status}`);
  }
  return body;
}

export const api = {
  catalog() { return request(screeningUrl, '/catalog'); },
  transactions() { return request(screeningUrl, '/transactions'); },
  transaction(id) { return request(screeningUrl, `/transactions/${id}`); },
  createTransaction(order) {
    return request(screeningUrl, '/transactions', {
      method: 'POST',
      body: JSON.stringify(order),
    });
  },
  retryTransaction(id) { return request(screeningUrl, `/transactions/${id}/retry`, { method: 'POST' }); },
  syncTicket(id) { return request(screeningUrl, `/transactions/${id}/sync-ticket`, { method: 'POST' }); },
  actors() { return request(casesUrl, '/actors'); },
  tickets() { return request(casesUrl, '/tickets'); },
  ticket(id) { return request(casesUrl, `/tickets/${id}`); },
  dashboard() { return request(casesUrl, '/dashboard'); },
  ticketAction(id, action, actorId, body = {}) {
    return request(casesUrl, `/tickets/${id}/${action}`, {
      method: 'POST',
      headers: { 'X-Actor-Id': String(actorId) },
      body: JSON.stringify(body),
    });
  },
};
