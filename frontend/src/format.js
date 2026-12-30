export function formatMoney(value) {
  return new Intl.NumberFormat('es-ES', { style: 'currency', currency: 'EUR' }).format(Number(value || 0));
}

export function formatDate(value) {
  return value ? new Intl.DateTimeFormat('es-ES', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value)) : '—';
}

export function statusLabel(value) {
  const labels = {
    PENDING_SCREENING: 'Evaluando',
    NORMAL: 'Sin alerta',
    HELD_FOR_REVIEW: 'Retenido',
    BLOCKED: 'Bloqueado',
    RELEASED: 'Liberado',
    OPEN: 'Abierto',
    IN_REVIEW: 'En revisión',
    WAITING_ON_DEPARTMENT: 'Esperando respuesta',
    RESOLVED: 'Resuelto',
    PENDING_RETRY: 'Pendiente de reintento',
  };
  return labels[value] || value || '—';
}
