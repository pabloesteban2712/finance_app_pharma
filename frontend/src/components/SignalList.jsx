import React from 'react';

export default function SignalList({ signals }) {
  if (!signals?.length) return null;

  return <div className="signalList">
    {signals.map(function renderSignal(signal) {
      return <span key={signal.code} title={signal.description}>{signal.code}</span>;
    })}
  </div>;
}
