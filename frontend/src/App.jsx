import { useEffect, useState } from 'react';
import { api } from './api/client.js';
import Sidebar from './components/Sidebar.jsx';
import Topbar from './components/Topbar.jsx';
import AnalyticsPage from './pages/AnalyticsPage.jsx';
import CallsPage from './pages/CallsPage.jsx';
import EvaluationsPage from './pages/EvaluationsPage.jsx';
import OverviewPage from './pages/OverviewPage.jsx';
import PoliciesPage from './pages/PoliciesPage.jsx';
import ViolationsPage from './pages/ViolationsPage.jsx';
import { useTaskTracking } from './hooks/useTaskTracking.js';

const pageTitles = {
  overview: 'Overview', calls: 'Calls', evaluations: 'Evaluations',
  violations: 'Violations', policies: 'Policies', analytics: 'Analytics',
};

export default function App() {
  const [activePage, setActivePage] = useState('overview');
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [apiState, setApiState] = useState('checking');
  const [systemInfo, setSystemInfo] = useState(null);
  const { tasks, addTask, removeTask, pollError } = useTaskTracking();

  useEffect(() => {
    let active = true;
    Promise.all([api.getHealth(), api.getSystemInfo()])
      .then(([, info]) => {
        if (!active) return;
        setApiState('online');
        setSystemInfo(info);
      })
      .catch(() => {
        if (active) setApiState('offline');
      });
    return () => { active = false; };
  }, []);

  function pageContent() {
    switch (activePage) {
      case 'calls': return <CallsPage onTaskSubmitted={addTask} />;
      case 'evaluations': return <EvaluationsPage tasks={tasks} onTrackTask={addTask} onRemoveTask={removeTask} pollError={pollError} />;
      case 'violations': return <ViolationsPage />;
      case 'policies': return <PoliciesPage />;
      case 'analytics': return <AnalyticsPage />;
      default: return <OverviewPage tasks={tasks} onNavigate={setActivePage} systemInfo={systemInfo} />;
    }
  }

  return (
    <div className="app-shell">
      <Sidebar
        activePage={activePage}
        onNavigate={setActivePage}
        mobileOpen={mobileNavOpen}
        onClose={() => setMobileNavOpen(false)}
        apiState={apiState}
        activeTaskCount={tasks.filter((task) => !['SUCCESS', 'FAILURE', 'REVOKED', 'UNKNOWN', 'UNAVAILABLE'].includes(task.state)).length}
      />
      <div className="app-main">
        <Topbar title={pageTitles[activePage]} apiState={apiState} onMenu={() => setMobileNavOpen(true)} />
        <main className="main-content" id="main-content">
          {pageContent()}
          <footer className="page-footer"><span>VigilAI Safety Operations</span><span>Built for traceable AI oversight</span></footer>
        </main>
      </div>
    </div>
  );
}
