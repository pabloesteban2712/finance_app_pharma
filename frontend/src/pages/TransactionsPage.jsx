import React, { useEffect, useState } from 'react';
import { api } from '../api.js';
import { formatDate, formatMoney, statusLabel } from '../format.js';
import SignalList from '../components/SignalList.jsx';
import StatusBadge from '../components/StatusBadge.jsx';

export default function TransactionsPage({ transactions, focusedTransactionId, actor, busy, runAction, openTickets }) {
  const [selected, setSelected] = useState(null);

  useEffect(function openFocusedTransaction() {
    if (!focusedTransactionId) return;
    let active = true;
    api.transaction(focusedTransactionId).then(function showTransaction(order) {
      if (active) setSelected(order);
    }).catch(function clearTransaction() {
      if (active) setSelected(null);
    });
    return function cancelSelection() { active = false; };
  }, [focusedTransactionId]);

  async function selectTransaction(id) {
    try {
      setSelected(await api.transaction(id));
    } catch { setSelected(null); }
  }

  async function retrySelected(action) {
    if (!selected || actor?.role !== 'ADMIN') return;
    try {
      const updated = await runAction(function retryAction() {
        return action === 'evaluation'
          ? api.retryTransaction(selected.id, actor.id)
          : api.syncTicket(selected.id, actor.id);
      });
      setSelected(updated);
    } catch { return; }
  }

  return (
    <div className="twoColumns wideLeft transactionsPage">
      <section className="panel">
        <div className="sectionHeading"><div><p className="eyebrow">PEDIDOS NUEVOS</p><h2>Transacciones</h2></div><span className="softBadge">{transactions.length} recientes</span></div>
        {transactions.length === 0 && <p className="emptyState">Todavía no hay pedidos nuevos. {actor?.role === 'ADMIN' ? 'Crea uno desde Nuevo pedido.' : 'Un administrador puede crear el primero.'}</p>}
        <div className="tableWrap"><table><thead><tr><th>Pedido</th><th>Empresa / cliente</th><th>Importe</th><th>Evaluación</th><th>Fecha</th></tr></thead><tbody>
          {transactions.map(function renderTransaction(order) {
            return <tr key={order.id} className={selected?.id === order.id ? 'selectedRow' : ''} onClick={function selectRow() { selectTransaction(order.id); }}>
              <td><strong>#{order.id}</strong></td><td>{order.companyName}<small>{order.clientName}</small></td>
              <td>{formatMoney(order.amount)}</td><td><StatusBadge value={order.decision || order.orderStatus} variant={order.decision === 'FRAUD' ? 'danger' : order.decision === 'NO_FRAUD' ? 'safe' : 'pending'} /></td><td>{formatDate(order.occurredAt)}</td>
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
            <SignalList signals={selected.signals} />
            {selected.evidenceCodes?.length > 0 && <p className="muted">Señales citadas: {selected.evidenceCodes.join(', ')}</p>}
            {actor?.role === 'ADMIN' && selected.evaluationStatus === 'PENDING_RETRY' && <button className="secondaryButton" disabled={busy} onClick={function retryEvaluation() { retrySelected('evaluation'); }}>Reintentar evaluación</button>}
            {actor?.role === 'ADMIN' && selected.decision === 'FRAUD' && !selected.ticketId && <button className="secondaryButton" disabled={busy} onClick={function syncTicket() { retrySelected('ticket'); }}>Crear ticket pendiente</button>}
            {selected.ticketId && <button className="secondaryButton" onClick={openTickets}>Abrir cola de tickets</button>}
          </>}
        </div>
      </aside>
    </div>
  );
}
