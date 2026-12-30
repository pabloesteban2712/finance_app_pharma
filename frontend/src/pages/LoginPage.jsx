import React from 'react';

const profileDescriptions = {
  CLIENT: 'Enviar un pedido de prueba y consultar su estado.',
  READER: 'Consultar transacciones, tickets e indicadores.',
  REVIEWER: 'Gestionar tickets, consultar departamentos y tomar decisiones.',
  ADMIN: 'Acceder a todas las secciones y gestionar reintentos.',
};

export default function LoginPage({ actors, loading, error, onLogin, onRetry }) {
  return (
    <main className="loginPage">
      <div className="loginBrand brandBlock">
        <span className="brandMark" aria-hidden="true">✦</span>
        <div className="brandText"><strong>INSUD<span>PHARMA</span></strong><small>CONTROL DE FRAUDE</small></div>
      </div>
      <section className="panel loginPanel">
        <p className="eyebrow">ACCESO DE DEMOSTRACIÓN</p>
        <h1>Iniciar sesión</h1>
        <p className="muted">Elige el perfil con el que quieres entrar.</p>
        {loading && <p className="muted">Cargando perfiles…</p>}
        {error && <div className="alert error" role="alert">{error}<button className="secondaryButton" onClick={onRetry}>Reintentar</button></div>}
        {!loading && <div className="profileList">
          {actors.map(function renderProfile(actor) {
            return <button key={actor.id} type="button" className="profileOption" onClick={function selectProfile() { onLogin(actor); }}>
              <span><strong>{actor.displayName}</strong><small>{profileDescriptions[actor.role]}</small></span>
              <span aria-hidden="true">→</span>
            </button>;
          })}
        </div>}
      </section>
      <p className="loginNote">Selección de perfil para pruebas, sin contraseña.</p>
    </main>
  );
}
