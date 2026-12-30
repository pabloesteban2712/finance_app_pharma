import React from 'react';
import { formatMoney } from '../format.js';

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

function BarChart({ title, rows, labelKey }) {
  const maximum = Math.max(1, ...rows.map(function countRow(item) { return Number(item.transactions); }));
  return <section className="panel chartPanel">
    <h3>{title}</h3>
    {rows.length === 0 && <p className="muted">Aún no hay pedidos nuevos.</p>}
    {rows.map(function renderBar(item, index) {
      const percent = Number(item.transactions) / maximum * 100;
      return <div className="barRow" key={item[labelKey] || index}>
        <div className="barLabels"><span>{item[labelKey]}</span><strong>{item.transactions} pedidos · {item.flagged} señalados</strong></div>
        <div className="barTrack" role="img" aria-label={`${item[labelKey]}: ${item.transactions} pedidos, ${item.flagged} señalados`}>
          <div className="barFill" style={{ width: `${percent}%` }} />
        </div>
      </div>;
    })}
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
    ['Resueltos en 24 horas', `${dashboard.resolvedWithin24Hours} · ${dashboard.resolutionWithin24Share}%`],
    ['Tiempo medio de resolución', dashboard.averageResolutionHours == null ? '—' : `${dashboard.averageResolutionHours} h`],
  ];

  return <div>
    <div className="sectionHeading dashboardHeading"><div><p className="eyebrow">VISIÓN GENERAL</p><h2>Dashboard</h2><p className="dashboardSummary">Riesgo, actividad y carga operativa de los pedidos nuevos.</p></div><span className="softBadge">Solo pedidos nuevos de la demo</span></div>
    <div className="metricGrid">{metrics.map(function renderMetric([label, value]) { return <div className="metricCard" key={label}><span>{label}</span><strong>{value}</strong></div>; })}</div>
    <div className="dashboardGrid">
      <section className="panel slaPanel"><div className="panelTitleRow"><h3>Salud operativa</h3><span className="softBadge">SLA 24 h</span></div><div className="slaHighlight"><strong>{dashboard.resolutionWithin24Share}%</strong><span>de los tickets resueltos dentro de 24 horas</span></div><div className="resultMeta"><span>Tickets resueltos</span><strong>{dashboard.resolvedTickets}</strong></div><div className="resultMeta"><span>Más antiguo abierto</span><strong>{dashboard.oldestOpenHours == null ? '—' : `${dashboard.oldestOpenHours} h`}</strong></div></section>
      <section className="panel"><h3>Tickets abiertos por departamento</h3>{dashboard.byDepartment.length === 0 && <p className="muted">No hay tickets abiertos.</p>}{dashboard.byDepartment.map(function renderDepartment(item) { return <div className="resultMeta" key={item.department}><span>{item.department}</span><strong>{item.total}</strong></div>; })}</section>
      <BarChart title="Pedidos por país" rows={dashboard.byCountry} labelKey="countryCode" />
      <BarChart title="Actividad diaria" rows={dashboard.byDay} labelKey="day" />
      <BarChart title="Canales" rows={dashboard.byChannel} labelKey="channel" />
      <section className="panel"><h3>Categorías</h3>{dashboard.byCategory.map(function renderCategory(item) { return <div className="resultMeta" key={item.category}><span>{item.category}</span><strong>{item.transactions} pedidos · {item.flagged} señalados</strong></div>; })}</section>
    </div>
    <div className="breakdownGrid">
      <BreakdownTable title="Empresas" rows={dashboard.byCompany} labelKey="companyName" />
      <BreakdownTable title="Clientes" rows={dashboard.byClient} labelKey="clientName" secondaryKey="companyName" />
      <BreakdownTable title="Productos" rows={dashboard.byProduct} labelKey="productName" secondaryKey="category" />
    </div>
  </div>;
}
