import React from 'react';

const signalNames = {
  INSUFFICIENT_HISTORY: 'Historial insuficiente',
  NEW_COUNTRY: 'País nuevo',
  MISSING_DEVICE: 'Dispositivo no informado',
  NEW_DEVICE: 'Dispositivo nuevo',
  UNUSUAL_AMOUNT: 'Importe inusual',
  ORDER_BURST: 'Pedidos muy seguidos',
  NEW_CATEGORY: 'Categoría nueva',
  UNKNOWN_INDUSTRY_PROFILE: 'Sector sin referencia',
  INDUSTRY_MISMATCH: 'Categoría fuera del sector',
  RECENT_CLIENT_HIGH_VALUE: 'Cliente reciente y pedido alto',
};

export default function SignalList({ signals }) {
  if (!signals?.length) return null;

  return <div className="signalList">
    {signals.map(function renderSignal(signal) {
      return <span key={signal.code} title={signal.description}>{signalNames[signal.code] || signal.description || 'Señal de riesgo'}</span>;
    })}
  </div>;
}
