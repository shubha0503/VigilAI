import Icon from './Icon.jsx';

export default function Topbar({ title, apiState, onMenu }) {
  return (
    <header className="topbar">
      <div className="topbar-title-wrap">
        <button className="icon-button mobile-menu" onClick={onMenu} aria-label="Open navigation"><Icon name="menu" /></button>
        <nav className="breadcrumb" aria-label="Breadcrumb"><span>Workspace</span><span className="breadcrumb-sep" aria-hidden="true">/</span><strong aria-current="page">{title}</strong></nav>
      </div>
      <div className="topbar-actions">
        <span className={`connection-pill connection-pill--${apiState}`} role="status" aria-live="polite"><span className="connection-dot" />API {apiState === 'online' ? 'connected' : apiState === 'checking' ? 'checking' : 'unavailable'}</span>
        <span className="topbar-divider" />
        <span className="topbar-help">Safety workspace</span>
        <div className="topbar-avatar" aria-label="Safety team">ST</div>
      </div>
    </header>
  );
}
