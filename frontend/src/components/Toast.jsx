import Icon from './Icon.jsx';

export default function Toast({ message, onDismiss }) {
  if (!message) return null;
  const tone = message.tone === 'danger' ? 'danger' : 'success';
  return (
    <div className={`toast toast--${tone}`} role={tone === 'danger' ? 'alert' : 'status'} aria-live={tone === 'danger' ? 'assertive' : 'polite'}>
      <span className="toast-mark" aria-hidden="true">{tone === 'danger' ? '!' : '✓'}</span>
      <p>{message.text}</p>
      <button className="icon-button" type="button" aria-label="Dismiss notification" onClick={onDismiss}><Icon name="close" size={15} /></button>
    </div>
  );
}
