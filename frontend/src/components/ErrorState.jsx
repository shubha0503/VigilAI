export default function ErrorState({ message, onRetry }) {
  return <div className="error-state" role="alert"><span>{message}</span>{onRetry && <button className="text-button" onClick={onRetry}>Try again</button>}</div>;
}
