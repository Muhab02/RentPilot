import React from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import './styles.css';
// Tenants have no account, so their return page must not require sign-in.
function RentReturn() {
  const reference = new URLSearchParams(window.location.search).get('reference');
  return <div className="login-shell"><div className="login-card">
    <h1>Thank you.</h1>
    <p>If you completed your payment, we are now confirming it. Please don't pay again. Your landlord can confirm the status.</p>
    {reference && <p className="muted">Reference: {reference}</p>}
  </div></div>;
}

const isRentReturn = window.location.pathname.startsWith('/payments/return');
createRoot(document.getElementById('root')).render(isRentReturn ? <RentReturn /> : <App />);
