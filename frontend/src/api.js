const screeningUrl = import.meta.env.VITE_SCREENING_API || 'http://localhost:8000';
const casesUrl = import.meta.env.VITE_CASES_API || 'http://localhost:8001';

function actorHeaders(actorId) {
  return { 'X-Actor-Id': String(actorId) };
}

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
  createTransaction(order, actorId) {
    return request(screeningUrl, '/transactions', {
      method: 'POST',
      headers: actorHeaders(actorId),
      body: JSON.stringify(order),
    });
  },
  retryTransaction(id, actorId) {
    return request(screeningUrl, `/transactions/${id}/retry`, {
      method: 'POST', headers: actorHeaders(actorId),
    });
  },
  syncTicket(id, actorId) {
    return request(screeningUrl, `/transactions/${id}/sync-ticket`, {
      method: 'POST', headers: actorHeaders(actorId),
    });
  },
  actors() { return request(casesUrl, '/actors'); },
  tickets() { return request(casesUrl, '/tickets'); },
  ticket(id) { return request(casesUrl, `/tickets/${id}`); },
  dashboard() { return request(casesUrl, '/dashboard'); },
  ticketAction(id, action, actorId, body = {}) {
    return request(casesUrl, `/tickets/${id}/${action}`, {
      method: 'POST',
      headers: actorHeaders(actorId),
      body: JSON.stringify(body),
    });
  },
};
