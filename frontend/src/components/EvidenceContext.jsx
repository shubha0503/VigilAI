export default function EvidenceContext({ transcript, start, end }) {
  if (typeof transcript !== 'string' || !Number.isInteger(start) || !Number.isInteger(end)) {
    return null;
  }
  if (start < 0 || end <= start || end > transcript.length) return null;

  const contextStart = Math.max(0, start - 100);
  const contextEnd = Math.min(transcript.length, end + 140);
  return (
    <p className="transcript-context">
      {contextStart > 0 ? '…' : ''}
      {transcript.slice(contextStart, start)}
      <mark>{transcript.slice(start, end)}</mark>
      {transcript.slice(end, contextEnd)}
      {contextEnd < transcript.length ? '…' : ''}
    </p>
  );
}
