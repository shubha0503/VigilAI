const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000')
  .replace(/\/$/, '');
const API_PREFIX = '/api/v1';
const REQUEST_TIMEOUT_MS = 15000;

export class ApiError extends Error {
  constructor(message, { status = 0, code = 'network_error' } = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }
}

function makeQuery(values = {}) {
  const query = new URLSearchParams();
  Object.entries(values).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') query.set(key, String(value));
  });
  const suffix = query.toString();
  return suffix ? `?${suffix}` : '';
}

async function request(path, options = {}) {
  const { timeoutMs = REQUEST_TIMEOUT_MS, signal: externalSignal, ...fetchOptions } = options;
  const controller = new AbortController();
  const timeout = globalThis.setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(`${API_BASE_URL}${API_PREFIX}${path}`, {
      ...fetchOptions,
      signal: externalSignal ? AbortSignal.any([externalSignal, controller.signal]) : controller.signal,
      headers: {
        Accept: 'application/json',
        ...(fetchOptions.body ? { 'Content-Type': 'application/json' } : {}),
        ...fetchOptions.headers,
      },
    });
    let payload = null;
    try {
      payload = await response.json();
    } catch (error) {
      if (error?.name === 'AbortError') throw error;
      // Empty or non-JSON responses become a generic HTTP error below.
    }

    if (!response.ok) {
      throw new ApiError(
        typeof payload?.message === 'string' ? payload.message : `Request failed (${response.status}).`,
        { status: response.status, code: payload?.code || 'http_error' },
      );
    }
    return payload;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (error?.name === 'AbortError') {
      throw new ApiError('The request timed out. Please try again.', { code: 'timeout' });
    }
    throw new ApiError('Could not reach the VigilAI API. Check the backend and API URL.');
  } finally {
    globalThis.clearTimeout(timeout);
  }
}

export const api = {
  getHealth: () => request('/health'),
  getSystemInfo: () => request('/system/info'),
  getCalls: (params = {}) => request(`/calls${makeQuery(params)}`),
  getCall: (callId) => request(`/calls/${encodeURIComponent(callId)}`),
  getCallTranscript: (callId) => request(`/calls/${encodeURIComponent(callId)}/transcript`),
  submitEvaluation: (callId) => request('/evaluations', {
    method: 'POST',
    body: JSON.stringify({ call_id: callId }),
  }),
  getEvaluationTask: (taskId) => request(`/evaluations/tasks/${encodeURIComponent(taskId)}`),
  getEvaluations: (params = {}) => request(`/evaluations${makeQuery(params)}`),
  getEvaluation: (evaluationId) => request(`/evaluations/${encodeURIComponent(evaluationId)}`),
  getViolations: (params = {}) => request(`/violations${makeQuery(params)}`),
  getViolation: (violationId) => request(`/violations/${encodeURIComponent(violationId)}`),
  getPolicies: (params = {}) => request(`/policies${makeQuery(params)}`),
  getPolicy: (policyId) => request(`/policies/${encodeURIComponent(policyId)}`),
  getPolicyVersions: (policyCode, params = {}) => request(`/policies/${encodeURIComponent(policyCode)}/versions${makeQuery(params)}`),
  getAnalytics: (params = {}) => request(`/analytics/summary${makeQuery(params)}`),
};

export const apiBaseUrl = API_BASE_URL;
