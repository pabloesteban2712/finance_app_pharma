import React, { useState } from 'react';
import { api } from './api.js';
import { formatDate, formatMoney, statusLabel } from './format.js';

export default function TransactionsPage({ transactions, busy, runAction, openTickets }) {
  const [selected, setSelected] = useState(null);

  async function selectTransaction(id) {
    try {
      setSelected(await api.transaction(id));
    } catch { setSelected(null); }
  }

  async function retrySelected(action) {
    if (!selected) return;
    try {
      const updated = await runAction(function retryAction() {
        return action === 'evaluation' ? api.retryTransaction(selected.id) : api.syncTicket(selected.id);
      });
      setSelected(updated);
    } catch { /* The shared alert shows the error. */ }
  }

  return (
    <div className="twoColumns wideLeft">
      <section className="panel">
        <div className="sectionHeading"><div><p className="eyebrow">PEDIDOS NUEVOS</p><h2>Transacciones</h2></div><span className="softBadge">{transactions.length} recientes</span></div>
        {transactions.length === 0 && <p className="emptyState">Todavía no hay pedidos nuevos. Crea uno desde la primera pestaña.</p>}
        <div className="tableWrap"><table><thead><tr><th>Pedido</th><th>Empresa / cliente</th><th>Importe</th><th>Evaluación</th><th>Fecha</th></tr></thead><tbody>
          {transactions.map(function renderTransaction(order) {
            return <tr key={order.id} className={selected?.id === order.id ? 'selectedRow' : ''} onClick={function selectRow() { selectTransaction(order.id); }}>
              <td><strong>#{order.id}</strong></td><td>{order.companyName}<small>{order.clientName}</small></td>
              <td>{formatMoney(order.amount)}</td><td><span className={`status ${order.decision === 'FRAUD' ? 'danger' : order.decision === 'NO_FRAUD' ? 'safe' : 'pending'}`}>{order.decision || statusLabel(order.orderStatus)}</span></td><td>{formatDate(order.occurredAt)}</td>
            </tr>;
          })}
        </tbody></table></div>
      </section>
      <aside className="sideStack">
        <div className="panel detailPanel">
          {!selected && <p className="emptyState">Selecciona una transacción para ver su evaluación.</p>}
          {selected && <>
            <p className="eyebrow">TRANSACCIÓN #{selected.id}</p>
            <h3>{selected.companyName}</h3>
            <p className="muted">{selected.clientName} · {selected.channel} · {selected.countryCode}</p>
            <div className="detailAmount">{formatMoney(selected.amount)}</div>
            <div className="resultMeta"><span>Pedido</span><strong>{statusLabel(selected.orderStatus)}</strong></div>
            <div className="resultMeta"><span>Evaluación</span><strong>{selected.decision || statusLabel(selected.evaluationStatus)}</strong></div>
            <div className="resultMeta"><span>Fuente</span><strong>{selected.modelName === 'demo-mock' ? 'LLM simulado' : selected.decisionSource || '—'}</strong></div>
            <div className="resultMeta"><span>Versión</span><strong>{selected.promptVersion || selected.ruleVersion || '—'}</strong></div>
            <p className="explanation">{selected.explanation || selected.errorMessage || 'Sin evaluación todavía.'}</p>
            {selected.signals?.length > 0 && <div className="signalList">{selected.signals.map(function renderSignal(signal) { return <span key={signal.code}>{signal.code}</span>; })}</div>}
            {selected.evidenceCodes?.length > 0 && <p className="muted">Señales citadas: {selected.evidenceCodes.join(', ')}</p>}
            {selected.evaluationStatus === 'PENDING_RETRY' && <button className="secondaryButton" disabled={busy} onClick={function retryEvaluation() { retrySelected('evaluation'); }}>Reintentar evaluación</button>}
            {selected.decision === 'FRAUD' && !selected.ticketId && <button className="secondaryButton" disabled={busy} onClick={function syncTicket() { retrySelected('ticket'); }}>Crear ticket pendiente</button>}
            {selected.ticketId && <button className="secondaryButton" onClick={openTickets}>Abrir cola de tickets</button>}
          </>}
        </div>
      </aside>
    </div>
  );
}
