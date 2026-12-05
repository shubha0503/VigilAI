import { useCallback, useEffect, useState } from 'react';
import { api } from '../api/client.js';

const STORAGE_KEY = 'vigilai.tracked-evaluation-tasks';
const POLL_INTERVAL_MS = 4000;
const TERMINAL_STATES = new Set(['SUCCESS', 'FAILURE', 'REVOKED', 'UNKNOWN', 'UNAVAILABLE']);

function readStoredTasks() {
  try {
    const stored = JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]');
    return Array.isArray(stored) ? stored.filter((item) => item?.task_id) : [];
  } catch {
    return [];
  }
}

export function useTaskTracking() {
  const [tasks, setTasks] = useState(readStoredTasks);
  const [pollError, setPollError] = useState('');

  useEffect(() => {
    const safeTasks = tasks.map(({ task_id, call_id, state, progress, evaluation_id }) => ({
      task_id, call_id, state, progress, evaluation_id,
    }));
    localStorage.setItem(STORAGE_KEY, JSON.stringify(safeTasks));
  }, [tasks]);

  useEffect(() => {
    const hasWork = tasks.some((task) => (
      !TERMINAL_STATES.has(task.state)
      || (task.state === 'SUCCESS' && task.evaluation_id && !task.evaluation && !task.evaluation_error)
    ));
    if (!hasWork) return undefined;
    let active = true;
    let timer;
    const poll = async () => {
      const pending = tasks.filter((task) => (
        !TERMINAL_STATES.has(task.state)
        || (task.state === 'SUCCESS' && task.evaluation_id && !task.evaluation && !task.evaluation_error)
      ));
      const results = await Promise.allSettled(
        pending.map(async (task) => {
          const status = TERMINAL_STATES.has(task.state)
            ? task
            : await api.getEvaluationTask(task.task_id);
          const evaluationId = status.evaluation_id || status.result?.evaluation_id;
          let evaluation;
          let evaluationError = '';
          if (status.state === 'SUCCESS' && evaluationId) {
            try {
              evaluation = await api.getEvaluation(evaluationId);
            } catch {
              evaluationError = 'Evaluation details could not be loaded.';
            }
          }
          return { taskId: task.task_id, status, evaluation, evaluationError };
        }),
      );
      if (!active) return;
      const updates = new Map();
      results.forEach((result) => {
        if (result.status === 'fulfilled') {
          const { status, evaluation, evaluationError } = result.value;
          updates.set(result.value.taskId, {
            ...status,
            ...(evaluation ? { evaluation } : {}),
            ...(evaluationError ? { evaluation_error: evaluationError } : {}),
          });
        }
      });
      if (results.some((result) => result.status === 'rejected')) {
        setPollError('Task status could not be refreshed. The dashboard will retry.');
      } else {
        setPollError('');
      }
      setTasks((current) => {
        let changed = false;
        const next = current.map((task) => {
          const update = updates.get(task.task_id);
          if (!update || Object.entries(update).every(([key, value]) => task[key] === value)) {
            return task;
          }
          changed = true;
          return { ...task, ...update };
        });
        return changed ? next : current;
      });
      if (active) timer = window.setTimeout(poll, POLL_INTERVAL_MS);
    };
    void poll();
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [tasks]);

  const addTask = useCallback((task) => {
    setTasks((current) => {
      const existing = current.find((item) => item.task_id === task.task_id);
      if (existing) return current;
      return [task, ...current].slice(0, 30);
    });
  }, []);

  const removeTask = useCallback((taskId) => {
    setTasks((current) => current.filter((task) => task.task_id !== taskId));
  }, []);

  return { tasks, addTask, removeTask, pollError };
}
