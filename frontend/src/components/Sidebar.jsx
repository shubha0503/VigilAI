import Icon from './Icon.jsx';

const items = [
  { id: 'overview', label: 'Overview', icon: 'overview' },
  { id: 'calls', label: 'Calls', icon: 'calls' },
  { id: 'evaluations', label: 'Evaluations', icon: 'evaluations' },
  { id: 'violations', label: 'Violations', icon: 'violations' },
  { id: 'policies', label: 'Policies', icon: 'policies' },
  { id: 'analytics', label: 'Analytics', icon: 'analytics' },
];

export default function Sidebar({ activePage, onNavigate, mobileOpen, onClose, apiState, activeTaskCount }) {
  return (
    <>
      {mobileOpen && <button className="sidebar-scrim" aria-label="Close navigation" onClick={onClose} />}
      <aside className={`sidebar ${mobileOpen ? 'sidebar--open' : ''}`} aria-label="Primary navigation">
        <div className="brand-lockup">
          <div className="brand-mark"><Icon name="shield" size={21} /></div>
          <div><span className="brand-name">VigilAI</span><span className="brand-caption">SAFETY OPERATIONS</span></div>
          <button className="icon-button sidebar-close" onClick={onClose} aria-label="Close navigation"><Icon name="close" /></button>
        </div>

        <div className="workspace-switcher">
          <span className="workspace-avatar">V</span>
          <span className="workspace-copy"><strong>Voice platform</strong><small>Workspace</small></span>
          <span className="workspace-chevron">⌄</span>
        </div>

        <p className="nav-label">MONITORING</p>
        <nav className="side-nav" aria-label="Monitoring pages">
          {items.map((item) => (
            <button
              className={`nav-item ${activePage === item.id ? 'nav-item--active' : ''}`}
              key={item.id}
              onClick={() => { onNavigate(item.id); onClose(); }}
              aria-current={activePage === item.id ? 'page' : undefined}
            >
              <Icon name={item.icon} /><span>{item.label}</span>
              {item.id === 'evaluations' && activeTaskCount > 0 && <span className="nav-counter" aria-label={`${activeTaskCount} active evaluation tasks`}>{activeTaskCount}</span>}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className={`sidebar-status sidebar-status--${apiState}`}><span className="status-pulse" /><div><strong>Backend API</strong><small>{apiState === 'online' ? 'Connected' : apiState === 'checking' ? 'Checking connection' : 'Unavailable'}</small></div></div>
          <div className="profile-row"><div className="profile-avatar">D</div><div><strong>Local developer</strong><small>Local workspace</small></div></div>
        </div>
      </aside>
    </>
  );
}
