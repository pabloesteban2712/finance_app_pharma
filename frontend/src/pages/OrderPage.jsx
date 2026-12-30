import React, { useState } from 'react';
import { api } from '../api.js';
import { formatMoney, statusLabel } from '../format.js';
import SignalList from '../components/SignalList.jsx';

export default function OrderPage({ catalog, actor, busy, runAction, openTransactions }) {
  const firstCompany = catalog.companies[0];
  const firstClient = catalog.clients.find(function inFirstCompany(client) { return client.companyId === firstCompany?.id; });
  const normalProduct = catalog.products.find(function typicalProduct(product) { return product.category === 'MEDICAL' && Number(product.unitPrice) === 100; }) || catalog.products[0];

  const [companyId, setCompanyId] = useState(firstCompany?.id || 0);
  const [clientId, setClientId] = useState(firstClient?.id || 0);
  const [channel, setChannel] = useState('WEB');
  const [paymentMethod, setPaymentMethod] = useState('CARD');
  const [countryCode, setCountryCode] = useState(firstClient?.countryCode || 'ES');
  const [deviceId, setDeviceId] = useState(`seed-${firstClient?.id}-device-1`);
  const [items, setItems] = useState([{ productId: normalProduct?.id || 0, quantity: 3 }]);
  const [result, setResult] = useState(null);
  const [scenario, setScenario] = useState('normal');

  const availableClients = catalog.clients.filter(function belongsToCompany(client) { return client.companyId === companyId; });
  const amount = items.reduce(function addItem(total, item) {
    const product = catalog.products.find(function matchesProduct(candidate) { return candidate.id === Number(item.productId); });
    return total + Number(product?.unitPrice || 0) * Number(item.quantity || 0);
  }, 0);

  function chooseCompany(nextCompanyId) {
    const nextClient = catalog.clients.find(function belongs(client) { return client.companyId === nextCompanyId; });
    setCompanyId(nextCompanyId);
    setClientId(nextClient?.id || 0);
    setCountryCode(nextClient?.countryCode || 'ES');
    setDeviceId(`seed-${nextClient?.id}-device-1`);
  }

  function chooseClient(nextClientId) {
    const nextClient = catalog.clients.find(function matches(client) { return client.id === nextClientId; });
    setClientId(nextClientId);
    setCountryCode(nextClient?.countryCode || 'ES');
    setDeviceId(`seed-${nextClientId}-device-1`);
  }

  function changeItem(index, patch) {
    setItems(function updateItems(previous) {
      return previous.map(function updateOne(item, itemIndex) {
        return itemIndex === index ? { ...item, ...patch } : item;
      });
    });
  }

  function getScenarioPreset(nextScenario) {
    const recentClient = catalog.clients[catalog.clients.length - 1];
    const preset = {
      companyId: firstCompany.id,
      clientId: firstClient.id,
      countryCode: firstClient.countryCode,
      deviceId: `seed-${firstClient.id}-device-1`,
      paymentMethod: 'CARD',
      channel: 'WEB',
      items: [{ productId: normalProduct.id, quantity: 3 }],
    };
    if (nextScenario === 'country') preset.countryCode = 'GB';
    if (nextScenario === 'device') preset.deviceId = `unknown-device-${Date.now()}`;
    if (nextScenario === 'amount') preset.items = [{ productId: normalProduct.id, quantity: 94 }];
    if (nextScenario === 'category') {
      const newProduct = catalog.products.find(function labProduct(product) { return product.category === 'LAB'; });
      preset.items = [{ productId: newProduct.id, quantity: 1 }];
    }
    if (nextScenario === 'recent') {
      preset.companyId = recentClient.companyId;
      preset.clientId = recentClient.id;
      preset.countryCode = recentClient.countryCode;
      preset.deviceId = `seed-${recentClient.id}-device-1`;
      preset.paymentMethod = 'BANK_TRANSFER';
      preset.items = [{ productId: normalProduct.id, quantity: 15 }];
    }
    return preset;
  }

  function applyScenario(nextScenario) {
    const preset = getScenarioPreset(nextScenario);
    setScenario(nextScenario);
    setResult(null);
    setCompanyId(preset.companyId);
    setClientId(preset.clientId);
    setCountryCode(preset.countryCode);
    setDeviceId(preset.deviceId);
    setPaymentMethod(preset.paymentMethod);
    setChannel(preset.channel);
    setItems(preset.items);
  }

  function buildOrder() {
    return {
      externalId: crypto.randomUUID(),
      companyId,
      clientId,
      channel,
      paymentMethod,
      countryCode: countryCode.toUpperCase(),
      deviceId: deviceId.trim() || null,
      items: items.map(function cleanItem(item) {
        return { productId: Number(item.productId), quantity: Number(item.quantity) };
      }),
    };
  }

  async function submitOrder(event) {
    event.preventDefault();
    try {
      const saved = await runAction(function saveOrder() { return api.createTransaction(buildOrder(), actor.id); });
      setResult(saved);
    } catch { return; }
  }

  async function createBurst() {
    try {
      const saved = await runAction(async function saveBurst() {
        let lastOrder = null;
        for (let index = 0; index < 3; index += 1) {
          lastOrder = await api.createTransaction(buildOrder(), actor.id);
        }
        return lastOrder;
      });
      setResult(saved);
      setScenario('burst');
    } catch { return; }
  }

  async function retryEvaluation() {
    try {
      const updated = await runAction(function runRetry() { return api.retryTransaction(result.id, actor.id); });
      setResult(updated);
    } catch { return; }
  }

  return (
    <div className="twoColumns">
      <section className="panel">
        <div className="sectionHeading"><div><p className="eyebrow">SIMULADOR DE PEDIDOS</p><h2>Crear transacción</h2></div><span className="softBadge">Datos sintéticos</span></div>
        <p className="muted">Elige un caso preparado y ajusta cualquier campo antes de enviarlo.</p>
        <div className="scenarioGrid">
          {[
            ['normal', 'Habitual'], ['country', 'País nuevo'], ['device', 'Dispositivo nuevo'],
            ['amount', 'Importe 9.400 €'], ['category', 'Categoría nueva'], ['recent', 'Cliente reciente'],
          ].map(function renderScenario([id, label]) {
            return <button type="button" key={id} className={scenario === id ? 'scenario active' : 'scenario'} onClick={function chooseScenario() { applyScenario(id); }}>{label}</button>;
          })}
        </div>

        <form onSubmit={submitOrder}>
          <div className="fieldGrid">
            <label>Empresa
              <select value={companyId} onChange={function changeCompany(event) { chooseCompany(Number(event.target.value)); }}>
                {catalog.companies.map(function renderCompany(company) { return <option key={company.id} value={company.id}>{company.name}</option>; })}
              </select>
            </label>
            <label>Cliente
              <select value={clientId} onChange={function changeClient(event) { chooseClient(Number(event.target.value)); }}>
                {availableClients.map(function renderClient(client) { return <option key={client.id} value={client.id}>{client.fullName}</option>; })}
              </select>
            </label>
            <label>Canal
              <select value={channel} onChange={function changeChannel(event) { setChannel(event.target.value); }}>
                <option>WEB</option><option>MOBILE</option><option>POS</option><option>API</option>
              </select>
            </label>
            <label>Método de pago
              <select value={paymentMethod} onChange={function changePayment(event) { setPaymentMethod(event.target.value); }}>
                <option value="CARD">Tarjeta</option><option value="BANK_TRANSFER">Transferencia</option><option value="WALLET">Wallet</option>
              </select>
            </label>
            <label>País del pedido
              <input value={countryCode} maxLength="2" onChange={function changeCountry(event) { setCountryCode(event.target.value); }} />
            </label>
            <label>Dispositivo
              <input value={deviceId} onChange={function changeDevice(event) { setDeviceId(event.target.value); }} />
            </label>
          </div>

          <div className="itemsHeading"><h3>Productos</h3><button className="textButton" type="button" onClick={function addItem() { setItems([...items, { productId: catalog.products[0].id, quantity: 1 }]); }}>+ Añadir producto</button></div>
          {items.map(function renderItem(item, index) {
            return <div className="itemRow" key={index}>
              <select aria-label={`Producto ${index + 1}`} value={item.productId} onChange={function changeProduct(event) { changeItem(index, { productId: Number(event.target.value) }); }}>
                {catalog.products.map(function renderProduct(product) { return <option key={product.id} value={product.id}>{product.name} · {formatMoney(product.unitPrice)}</option>; })}
              </select>
              <input aria-label={`Cantidad ${index + 1}`} type="number" min="1" max="1000" value={item.quantity} onChange={function changeQuantity(event) { changeItem(index, { quantity: Number(event.target.value) }); }} />
              <button type="button" className="removeButton" disabled={items.length === 1} onClick={function removeItem() { setItems(items.filter(function keepItem(_, itemIndex) { return itemIndex !== index; })); }}>×</button>
            </div>;
          })}
          <div className="orderTotal"><span>Total del pedido</span><strong>{formatMoney(amount)}</strong></div>
          <div className="formActions">
            <button type="submit" className="primaryButton" disabled={busy || !clientId}>Evaluar pedido</button>
            <button type="button" className="secondaryButton" disabled={busy} onClick={createBurst}>Crear ráfaga de 3 pedidos</button>
          </div>
        </form>
      </section>

      <aside className="sideStack">
        {actor.role === 'CLIENT'
          ? <div className="infoPanel"><p className="eyebrow">TU PEDIDO</p><h3>Envío de prueba</h3><p>Elige una empresa y un cliente de los datos de demostración. Al enviarlo, el pedido pasa por la evaluación automática.</p></div>
          : <div className="infoPanel"><p className="eyebrow">CÓMO FUNCIONA</p><h3>Cada pedido pasa por el backend</h3><p>Si no hay señales y existe historial suficiente, se registra <strong>NO_FRAUD</strong>. Una sola señal envía el caso al LLM. Un resultado <strong>FRAUD</strong> abre un ticket para revisión humana.</p></div>}
        {result && <div className="panel resultPanel">
          <p className="eyebrow">RESULTADO · #{result.id}</p>
          <h3>{actor.role === 'CLIENT' ? 'Pedido recibido' : result.decision || statusLabel(result.evaluationStatus)}</h3>
          <p>{actor.role === 'CLIENT' ? 'Puedes consultar el estado de tu pedido aquí.' : result.explanation || result.errorMessage || 'Evaluación en curso.'}</p>
          {actor.role === 'ADMIN' && <div className="resultMeta"><span>Fuente</span><strong>{result.modelName === 'demo-mock' ? 'LLM simulado' : result.decisionSource || '—'}</strong></div>}
          <div className="resultMeta"><span>Estado del pedido</span><strong>{statusLabel(result.orderStatus)}</strong></div>
          {actor.role === 'ADMIN' && <SignalList signals={result.signals} />}
          {result.ticketId && actor.role === 'ADMIN' && <button className="secondaryButton" onClick={openTransactions}>Ver transacción y ticket</button>}
          {result.evaluationStatus === 'PENDING_RETRY' && actor.role === 'ADMIN' && <button className="secondaryButton" disabled={busy} onClick={retryEvaluation}>Reintentar evaluación</button>}
        </div>}
      </aside>
    </div>
  );
}
