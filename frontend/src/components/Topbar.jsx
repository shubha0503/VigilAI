import Icon from './Icon.jsx';

export default function Topbar({ title, apiState, onMenu }) {
  return (
    <header className="topbar">
      <div className="topbar-title-wrap">
        <button className="icon-button mobile-menu" onClick={onMenu} aria-label="Open navigation"><Icon name="menu" /></button>
        <div className="breadcrumb"><span>Workspace</span><span className="breadcrumb-sep">/</span><strong>{title}</strong></div>
      </div>
      <div className="topbar-actions">
        <span className={`connection-pill connection-pill--${apiState}`}><span className="connection-dot" />API {apiState === 'online' ? 'connected' : apiState === 'checking' ? 'checking' : 'unavailable'}</span>
        <span className="topbar-divider" />
        <span className="topbar-help">Safety workspace</span>
        <div className="topbar-avatar" aria-label="Safety team">ST</div>
      </div>
    </header>
  );
}
