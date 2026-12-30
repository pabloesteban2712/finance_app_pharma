import React, { useEffect, useState } from 'react';
import { api } from './api.js';
import OrderPage from './pages/OrderPage.jsx';
import TransactionsPage from './pages/TransactionsPage.jsx';
import TicketsPage from './pages/TicketsPage.jsx';
import DashboardPage from './pages/DashboardPage.jsx';

const tabs = [
  ['order', 'Nuevo pedido'],
  ['transactions', 'Transacciones'],
  ['tickets', 'Tickets'],
  ['dashboard', 'Indicadores'],
];

export default function App() {
  const [activeTab, setActiveTab] = useState('order');
  const [catalog, setCatalog] = useState(null);
  const [actors, setActors] = useState([]);
  const [actorId, setActorId] = useState(null);
  const [transactions, setTransactions] = useState([]);
  const [focusedTransactionId, setFocusedTransactionId] = useState(null);
  const [tickets, setTickets] = useState([]);
  const [dashboard, setDashboard] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function refreshData() {
    try {
      const [nextCatalog, nextActors, nextTransactions, nextTickets, nextDashboard] = await Promise.all([
        api.catalog(), api.actors(), api.transactions(), api.tickets(), api.dashboard(),
      ]);
      setCatalog(nextCatalog);
      setActors(nextActors);
      setTransactions(nextTransactions);
      setTickets(nextTickets);
      setDashboard(nextDashboard);
      setActorId(function keepActor(previous) {
        const defaultActor = nextActors.find(function isClient(actor) { return actor.role === 'CLIENT'; }) || nextActors[0];
        return nextActors.some(function sameActor(actor) { return actor.id === previous; })
          ? previous : defaultActor?.id ?? null;
      });
      setError('');
    } catch (loadError) {
      setError(loadError.message);
    }
  }

  useEffect(function loadInitialData() {
    refreshData();
  }, []);

  async function runAction(action) {
    setBusy(true);
    setError('');
    try {
      const result = await action();
      await refreshData();
      return result;
    } catch (actionError) {
      setError(actionError.message);
      throw actionError;
    } finally {
      setBusy(false);
    }
  }

  const actor = actors.find(function selectedActor(item) { return item.id === actorId; });
  const visibleTabs = actor?.role === 'CLIENT'
    ? tabs.filter(function clientTab([id]) { return id === 'order'; })
    : actor?.role === 'ADMIN'
      ? tabs
      : tabs.filter(function internalTab([id]) { return id !== 'order'; });

  function changeActor(event) {
    const nextActorId = Number(event.target.value);
    const nextActor = actors.find(function selectedActor(item) { return item.id === nextActorId; });
    setActorId(nextActorId);
    if (nextActor?.role === 'CLIENT') setActiveTab('order');
    if (activeTab === 'order' && nextActor?.role !== 'CLIENT' && nextActor?.role !== 'ADMIN') {
      setActiveTab(nextActor?.role === 'READER' ? 'dashboard' : 'tickets');
    }
  }

  return (
    <div className="appShell">
      <header className="topBar">
        <div className="brandBlock">
          <span className="brandMark" aria-hidden="true">✦</span>
          <div className="brandText"><strong>INSUD<span>PHARMA</span></strong><small>CONTROL DE FRAUDE</small></div>
        </div>
        <div className="actorPicker">
          <label htmlFor="actor">Rol</label>
          <select id="actor" value={actorId ?? ''} onChange={changeActor}>
            {actors.map(function renderActor(item) {
              return <option key={item.id} value={item.id}>{item.displayName}</option>;
            })}
          </select>
        </div>
      </header>

      <main className="mainLayout">
        <div className="intro">
          <p className="eyebrow">{actor?.role === 'CLIENT' ? 'PORTAL DE PEDIDOS · DEMOSTRACIÓN' : 'PLATAFORMA INTERNA · DEMOSTRACIÓN'}</p>
          <h1>{actor?.role === 'CLIENT' ? 'Nuevo pedido' : 'Revisión de transacciones'}</h1>
          <p>{actor?.role === 'CLIENT' ? 'Prepara y envía un pedido como cliente de una empresa existente.' : 'Del pedido nuevo a una decisión humana, con cada paso explicado y registrado.'}</p>
        </div>

        <nav className="tabs" aria-label="Secciones">
          {visibleTabs.map(function renderTab([id, label]) {
            return <button key={id} className={activeTab === id ? 'active' : ''} onClick={function selectTab() { setFocusedTransactionId(null); setActiveTab(id); }}>{label}</button>;
          })}
        </nav>

        {error && <div className="alert error" role="alert">{error}</div>}
        {!catalog && !error && <div className="panel">Cargando datos de demostración…</div>}
        {catalog && (actor?.role === 'CLIENT' || actor?.role === 'ADMIN') && activeTab === 'order' && <OrderPage catalog={catalog} actor={actor} busy={busy} runAction={runAction} openTransactions={function openTransactions() { setFocusedTransactionId(null); setActiveTab('transactions'); }} />}
        {catalog && activeTab === 'transactions' && <TransactionsPage transactions={transactions} focusedTransactionId={focusedTransactionId} actor={actor} busy={busy} runAction={runAction} openTickets={function openTickets() { setActiveTab('tickets'); }} />}
        {catalog && activeTab === 'tickets' && <TicketsPage tickets={tickets} actor={actor} busy={busy} runAction={runAction} openTransaction={function openTransaction(id) { setFocusedTransactionId(id); setActiveTab('transactions'); }} />}
        {catalog && activeTab === 'dashboard' && <DashboardPage dashboard={dashboard} />}
      </main>
    </div>
  );
}
