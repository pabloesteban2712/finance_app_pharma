import React from 'react';
import { statusLabel } from '../format.js';

export default function StatusBadge({ value, variant }) {
  return <span className={`status ${variant}`}>{statusLabel(value)}</span>;
}
