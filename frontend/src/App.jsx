import React, { useEffect, useRef, useState } from 'react';
import { api } from './api.js';
import OrderPage from './pages/OrderPage.jsx';
import TransactionsPage from './pages/TransactionsPage.jsx';
import TicketsPage from './pages/TicketsPage.jsx';
import DashboardPage from './pages/DashboardPage.jsx';
import LoginPage from './pages/LoginPage.jsx';

const tabs = [
  ['order', 'Nuevo pedido'],
  ['transactions', 'Transacciones'],
  ['tickets', 'Tickets'],
  ['dashboard', 'Indicadores'],
];

function landingTab(role) {
  if (role === 'CLIENT' || role === 'ADMIN') return 'order';
  return role === 'REVIEWER' ? 'tickets' : 'dashboard';
}

export default function App() {
  const [activeTab, setActiveTab] = useState('order');
  const [catalog, setCatalog] = useState(null);
  const [actors, setActors] = useState([]);
  const [actorId, setActorId] = useState(function restoreSession() {
    const savedId = sessionStorage.getItem('insud-demo-actor');
    return savedId === null ? null : Number(savedId);
  });
  const [transactions, setTransactions] = useState([]);
  const [focusedTransactionId, setFocusedTransactionId] = useState(null);
  const [tickets, setTickets] = useState([]);
  const [dashboard, setDashboard] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [loadingProfiles, setLoadingProfiles] = useState(true);
  const requestVersion = useRef(0);

  async function loadProfiles() {
    setLoadingProfiles(true);
    try {
      setActors(await api.actors());
      setError('');
    } catch (loadError) {
      setError(loadError.message);
    } finally {
      setLoadingProfiles(false);
    }
  }

  async function refreshData(role) {
    const version = ++requestVersion.current;
    try {
      if (role === 'CLIENT') {
        const nextCatalog = await api.catalog();
        if (version === requestVersion.current) {
          setCatalog(nextCatalog);
          setError('');
        }
        return;
      }
      const [nextCatalog, nextTransactions, nextTickets, nextDashboard] = await Promise.all([
        api.catalog(), api.transactions(), api.tickets(), api.dashboard(),
      ]);
      if (version !== requestVersion.current) return;
      setCatalog(nextCatalog);
      setTransactions(nextTransactions);
      setTickets(nextTickets);
      setDashboard(nextDashboard);
      setError('');
    } catch (loadError) {
      if (version === requestVersion.current) setError(loadError.message);
    }
  }

  useEffect(function loadAvailableProfiles() {
    loadProfiles();
  }, []);

  const actor = actors.find(function selectedActor(item) { return item.id === actorId; });

  useEffect(function loadSessionData() {
    if (!actor) return;
    setActiveTab(landingTab(actor.role));
    refreshData(actor.role);
  }, [actor?.id]);

  function signIn(nextActor) {
    requestVersion.current += 1;
    sessionStorage.setItem('insud-demo-actor', String(nextActor.id));
    setActorId(nextActor.id);
    setActiveTab(landingTab(nextActor.role));
    setCatalog(null);
    setFocusedTransactionId(null);
    setError('');
  }

  function signOut() {
    requestVersion.current += 1;
    sessionStorage.removeItem('insud-demo-actor');
    setActorId(null);
    setCatalog(null);
    setTransactions([]);
    setTickets([]);
    setDashboard(null);
    setFocusedTransactionId(null);
    setError('');
  }

  async function runAction(action) {
    setBusy(true);
    setError('');
    try {
      const result = await action();
      await refreshData(actor.role);
      return result;
    } catch (actionError) {
      setError(actionError.message);
      throw actionError;
    } finally {
      setBusy(false);
    }
  }

  const visibleTabs = actor?.role === 'CLIENT'
    ? tabs.filter(function clientTab([id]) { return id === 'order'; })
    : actor?.role === 'ADMIN'
      ? tabs
      : tabs.filter(function internalTab([id]) { return id !== 'order'; });

  if (!actor) {
    return <LoginPage actors={actors} loading={loadingProfiles} error={error} onLogin={signIn} onRetry={loadProfiles} />;
  }

  return (
    <div className="appShell">
      <header className="topBar">
        <div className="brandBlock">
          <span className="brandMark" aria-hidden="true">✦</span>
          <div className="brandText"><strong>INSUD<span>PHARMA</span></strong><small>CONTROL DE FRAUDE</small></div>
        </div>
        <div className="sessionControls">
          <span>{actor.displayName}</span>
          <button type="button" className="secondaryButton" disabled={busy} onClick={signOut}>Cerrar sesión</button>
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
            const tabLabel = id === 'tickets' && actor.role !== 'READER' ? 'Gestionar ticket' : label;
            return <button key={id} className={activeTab === id ? 'active' : ''} onClick={function selectTab() { setFocusedTransactionId(null); setActiveTab(id); }}>{tabLabel}</button>;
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
