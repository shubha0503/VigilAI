export default function LoadingState({ label = 'Loading data…' }) {
  return <div className="loading-state" role="status"><span className="loading-spinner" />{label}</div>;
}
