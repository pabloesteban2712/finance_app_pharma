import React from 'react';
import { createRoot } from 'react-dom/client';
import App from './App.jsx';
import './styles/base.css';
import './styles/order.css';
import './styles/transactions.css';
import './styles/tickets.css';
import './styles/dashboard.css';
import './styles/login.css';

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
