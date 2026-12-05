export default function LoadingState({ label = 'Loading data…' }) {
  return (
    <div className="loading-state" role="status" aria-live="polite">
      <span className="loading-spinner" aria-hidden="true" />
      <span>{label}</span>
      <span className="loading-skeleton" aria-hidden="true"><i /><i /><i /></span>
    </div>
  );
}
