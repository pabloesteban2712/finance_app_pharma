import React from 'react';
import { formatMoney } from './format.js';

function BreakdownTable({ title, rows, labelKey, secondaryKey }) {
  return <section className="panel breakdownPanel">
    <h3>{title}</h3>
    {rows.length === 0 && <p className="muted">Aún no hay pedidos nuevos para este desglose.</p>}
    {rows.length > 0 && <div className="tableWrap"><table><thead><tr><th>Nombre</th><th>Pedidos</th><th>Importe</th><th>Señalados</th></tr></thead><tbody>
      {rows.map(function renderRow(item, index) {
        const flaggedShare = item.transactions ? Math.round(item.flagged / item.transactions * 100) : 0;
        return <tr key={item.productId || item.clientId || item.companyId || index}>
          <td><strong>{item[labelKey]}</strong>{secondaryKey && <small>{item[secondaryKey]}</small>}</td>
          <td>{item.transactions}</td><td>{formatMoney(item.amount)}</td><td>{item.flagged} · {flaggedShare}%</td>
        </tr>;
      })}
    </tbody></table></div>}
  </section>;
}

export default function DashboardPage({ dashboard }) {
  if (!dashboard) return <div className="panel">Cargando indicadores…</div>;
  const metrics = [
    ['Pedidos nuevos', dashboard.transactionCount],
    ['Importe recibido', formatMoney(dashboard.transactionAmount)],
    ['Pedidos señalados', `${dashboard.flaggedCount} · ${dashboard.flaggedShare}%`],
    ['Importe retenido', formatMoney(dashboard.heldAmount)],
    ['Importe bloqueado', formatMoney(dashboard.blockedAmount)],
    ['Tickets abiertos', dashboard.openTickets],
    ['Falsas alarmas', `${dashboard.falseAlarms} · ${dashboard.falseAlarmShare}%`],
    ['Tiempo medio de resolución', dashboard.averageResolutionHours == null ? '—' : `${dashboard.averageResolutionHours} h`],
  ];
  return <div>
    <div className="sectionHeading dashboardHeading"><div><p className="eyebrow">VISIÓN GENERAL</p><h2>Indicadores</h2></div><span className="softBadge">Solo pedidos nuevos de la demo</span></div>
    <div className="metricGrid">{metrics.map(function renderMetric([label, value]) { return <div className="metricCard" key={label}><span>{label}</span><strong>{value}</strong></div>; })}</div>
    <div className="dashboardGrid">
      <section className="panel"><h3>Tickets abiertos por departamento</h3>{dashboard.byDepartment.length === 0 && <p className="muted">No hay tickets abiertos.</p>}{dashboard.byDepartment.map(function renderDepartment(item) { return <div className="resultMeta" key={item.department}><span>{item.department}</span><strong>{item.total}</strong></div>; })}</section>
      <section className="panel"><h3>Pedidos por país</h3>{dashboard.byCountry.length === 0 && <p className="muted">No hay pedidos nuevos.</p>}{dashboard.byCountry.map(function renderCountry(item) { return <div className="resultMeta" key={item.countryCode}><span>{item.countryCode}</span><strong>{item.transactions} pedidos · {item.flagged} señalados</strong></div>; })}</section>
      <section className="panel"><h3>Actividad diaria</h3>{dashboard.byDay.length === 0 && <p className="muted">No hay actividad nueva.</p>}{dashboard.byDay.map(function renderDay(item) { return <div className="resultMeta" key={item.day}><span>{item.day}</span><strong>{item.transactions} pedidos · {formatMoney(item.amount)}</strong></div>; })}</section>
      <section className="panel"><h3>Canales</h3>{dashboard.byChannel.map(function renderChannel(item) { return <div className="resultMeta" key={item.channel}><span>{item.channel}</span><strong>{item.transactions} pedidos · {item.flagged} señalados</strong></div>; })}</section>
      <section className="panel"><h3>Categorías</h3>{dashboard.byCategory.map(function renderCategory(item) { return <div className="resultMeta" key={item.category}><span>{item.category}</span><strong>{item.transactions} pedidos · {item.flagged} señalados</strong></div>; })}</section>
    </div>
    <div className="breakdownGrid">
      <BreakdownTable title="Empresas" rows={dashboard.byCompany} labelKey="companyName" />
      <BreakdownTable title="Clientes" rows={dashboard.byClient} labelKey="clientName" secondaryKey="companyName" />
      <BreakdownTable title="Productos" rows={dashboard.byProduct} labelKey="productName" secondaryKey="category" />
    </div>
  </div>;
}
