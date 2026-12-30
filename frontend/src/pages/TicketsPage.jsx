import React, { useState } from 'react';
import { api } from '../api.js';
import { formatDate, formatMoney, statusLabel } from '../format.js';
import SignalList from '../components/SignalList.jsx';
import StatusBadge from '../components/StatusBadge.jsx';

const departmentNames = {
  FRAUD: 'Fraud Operations',
  CUSTOMER_CARE: 'Atención al Cliente',
  COMPLIANCE: 'Compliance',
};

export default function TicketsPage({ tickets, actor, busy, runAction, openTransaction }) {
  const [selected, setSelected] = useState(null);
  const [question, setQuestion] = useState('¿Reconoce el cliente este pedido?');
  const [answer, setAnswer] = useState('El cliente no reconoce el pedido.');
  const [note, setNote] = useState('Pedido no reconocido por el cliente.');
  const [targetDepartment, setTargetDepartment] = useState('CUSTOMER_CARE');
  const [forwardDepartment, setForwardDepartment] = useState('');
  const [forwardQuestion, setForwardQuestion] = useState('¿Podéis aportar una segunda opinión sobre este pedido?');

  async function selectTicket(id) {
    setForwardDepartment('');
    try { setSelected(await api.ticket(id)); }
    catch { setSelected(null); }
  }

  async function perform(action, body = {}) {
    if (!selected || !actor) return;
    try {
      const updated = await runAction(function sendAction() {
        return api.ticketAction(selected.id, action, actor.id, body);
      });
      setSelected(updated);
    } catch { return; }
  }

  const isAdmin = actor?.role === 'ADMIN';
  const canClaim = selected && !selected.currentAssigneeId && ['OPEN', 'WAITING_ON_DEPARTMENT'].includes(selected.status)
    && (isAdmin || actor?.role === 'REVIEWER');
  const canReview = selected?.status === 'IN_REVIEW' && (isAdmin || selected.currentAssigneeId === actor?.id);
  const canRespond = selected?.status === 'WAITING_ON_DEPARTMENT' && (isAdmin || selected.currentAssigneeId === actor?.id);

  return (
    <div className="twoColumns wideLeft ticketsPage">
      <section className="panel">
        <div className="sectionHeading"><div><p className="eyebrow">REVISIÓN HUMANA</p><h2>Cola de tickets</h2></div><span className="softBadge">{tickets.filter(function openTicket(ticket) { return ticket.status !== 'RESOLVED'; }).length} abiertos</span></div>
        {tickets.length === 0 && <p className="emptyState">Todavía no hay alertas FRAUD.</p>}
        <div className="ticketList">{tickets.map(function renderTicket(ticket) {
          return <button key={ticket.id} className={selected?.id === ticket.id ? 'ticketRow selected' : 'ticketRow'} onClick={function chooseTicket() { selectTicket(ticket.id); }}>
            <div><strong>Ticket #{ticket.id}</strong><small>Transacción #{ticket.transactionId} · {ticket.companyName} · {ticket.clientName}</small></div>
            <div><StatusBadge value={ticket.status} variant={ticket.status === 'RESOLVED' ? 'safe' : 'pending'} /><small>{departmentNames[ticket.currentDepartment]}</small></div>
            <strong>{formatMoney(ticket.amount)}</strong>
          </button>;
        })}</div>
      </section>

      <aside className="sideStack">
        <div className="panel detailPanel ticketDetail">
          {!selected && <p className="emptyState">Selecciona un ticket para consultar la explicación y tomar una acción.</p>}
          {selected && <>
            <p className="eyebrow">TICKET #{selected.id} · {statusLabel(selected.status)}</p>
            <h3>{selected.companyName}</h3>
            <p className="muted">{selected.clientName} · {formatDate(selected.createdAt)}</p>
            <div className="detailAmount">{formatMoney(selected.amount)}</div>
            <div className="resultMeta"><span>Transacción vinculada</span><strong>#{selected.transactionId}</strong></div>
            <button className="secondaryButton" onClick={function viewTransaction() { openTransaction(selected.transactionId); }}>Ver transacción #{selected.transactionId}</button>
            <div className="resultMeta"><span>Responsable actual</span><strong>{departmentNames[selected.currentDepartment]}</strong></div>
            <div className="resultMeta"><span>Decisión</span><strong>{selected.resolution || 'Pendiente'}</strong></div>
            <h4>Por qué se señaló</h4>
            <p className="explanation">{selected.explanation}</p>
            <SignalList signals={selected.signals} />
            <p className="muted">Señales citadas: {selected.evidenceCodes?.join(', ') || '—'} · Versión: {selected.promptVersion || selected.ruleVersion}</p>

            {selected.requests.length > 0 && <><h4>Consultas</h4>{selected.requests.map(function renderRequest(item) {
              return <div className="requestBox" key={item.id}><strong>{departmentNames[item.toDepartment]}</strong><p>{item.question}</p><small>{item.answer || 'Pendiente de respuesta'}</small></div>;
            })}</>}

            {canClaim && <button disabled={busy} className="primaryButton" onClick={function claim() { perform('claim'); }}>Tomar ticket</button>}
            {canReview && <div className="actionBlock">
              <h4>Consultar a otro departamento</h4>
              <select value={targetDepartment} onChange={function changeDepartment(event) { setTargetDepartment(event.target.value); }}><option value="CUSTOMER_CARE">Atención al Cliente</option><option value="COMPLIANCE">Compliance</option></select>
              <textarea value={question} onChange={function changeQuestion(event) { setQuestion(event.target.value); }} rows="3" />
              <button disabled={busy} className="secondaryButton" onClick={function refer() { perform('refer', { targetDepartment, question }); }}>Enviar consulta</button>
              <h4>Decisión final</h4>
              <textarea value={note} onChange={function changeNote(event) { setNote(event.target.value); }} rows="3" />
              <div className="formActions"><button disabled={busy} className="dangerButton" onClick={function confirm() { perform('resolve', { resolution: 'CONFIRMED_FRAUD', note }); }}>Confirmar fraude</button><button disabled={busy} className="secondaryButton" onClick={function release() { perform('resolve', { resolution: 'FALSE_ALARM', note }); }}>Liberar pedido</button></div>
            </div>}
            {canRespond && <div className="actionBlock">
              <h4>Respuesta del departamento</h4>
              <textarea value={answer} onChange={function changeAnswer(event) { setAnswer(event.target.value); }} rows="3" />
              <label>Después de responder
                <select value={forwardDepartment} onChange={function changeForward(event) { setForwardDepartment(event.target.value); }}>
                  <option value="">Devolver a Fraud Operations</option>
                  {selected.currentDepartment !== 'CUSTOMER_CARE' && <option value="CUSTOMER_CARE">Pasar a Atención al Cliente</option>}
                  {selected.currentDepartment !== 'COMPLIANCE' && <option value="COMPLIANCE">Pasar a Compliance</option>}
                </select>
              </label>
              {forwardDepartment && <textarea aria-label="Nueva pregunta" value={forwardQuestion} onChange={function changeForwardQuestion(event) { setForwardQuestion(event.target.value); }} rows="2" />}
              <button disabled={busy} className="primaryButton" onClick={function respond() { perform('respond', forwardDepartment ? { answer, targetDepartment: forwardDepartment, question: forwardQuestion } : { answer }); }}>Registrar respuesta</button>
            </div>}

            <h4>Historial</h4>
            <ol className="eventList">{selected.events.map(function renderEvent(event) { return <li key={event.id}><strong>{event.eventType}</strong><small>{event.actorName || 'Sistema'} · {formatDate(event.createdAt)}</small>{event.comment && <p>{event.comment}</p>}</li>; })}</ol>
          </>}
        </div>
      </aside>
    </div>
  );
}
