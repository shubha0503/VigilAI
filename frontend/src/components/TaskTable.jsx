import EmptyState from './EmptyState.jsx';
import StatusBadge from './StatusBadge.jsx';

const errorMessages = {
  evaluation_failed: 'Evaluation could not be completed.',
  task_not_found: 'Task was not found.',
  task_unavailable: 'Task status is temporarily unavailable.',
  task_failed: 'Task failed. Review the persisted evaluation history.',
};

export default function TaskTable({ tasks, onRemove, onViewEvaluation, compact = false }) {
  if (!tasks.length) {
    return <EmptyState compact={compact} title="No tracked evaluations yet" description="Submitted and manually tracked task IDs will appear here." />;
  }
  return (
    <div className="table-scroll">
      <table className="data-table task-table">
        <caption className="sr-only">Asynchronous evaluation tasks and processing status</caption>
        <thead><tr><th>Task</th><th>Call ID</th><th>Status</th><th>Progress</th><th>Evaluation</th>{onViewEvaluation && <th>Result</th>}{onRemove && <th><span className="sr-only">Actions</span></th>}</tr></thead>
        <tbody>
          {tasks.map((task) => (
            <tr key={task.task_id}>
              <td><code className="id-code">{task.task_id}</code></td>
              <td><code className="id-code">{task.call_id || '—'}</code></td>
              <td><StatusBadge state={task.state} />{task.error && <small className="task-error">{errorMessages[task.error] || 'Task status is unavailable.'}</small>}</td>
              <td>{task.progress == null ? <span className="muted">—</span> : <div className="progress-cell"><div className="progress-track"><span style={{ width: `${task.progress}%` }} /></div><small>{task.progress}%</small></div>}</td>
              <td>{task.evaluation_id ? <code className="id-code">{task.evaluation_id}</code> : <span className="muted">—</span>}</td>
              {onViewEvaluation && <td>{task.evaluation_id && <button className="text-button" onClick={() => onViewEvaluation(task.evaluation_id)}>View result</button>}</td>}
              {onRemove && <td><button className="text-button" onClick={() => onRemove(task.task_id)}>Stop tracking</button></td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
