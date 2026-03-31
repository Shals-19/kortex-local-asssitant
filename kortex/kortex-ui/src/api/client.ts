import type {
  Project,
  CreateProject,
  Problem,
  CreateProblem,
  Workflow,
  WorkflowRun,
  Decision,
  CreateDecision,
  Task,
  CreateTask,
  UndoEntry,
  AuditEntry,
  AuditFilters,
  Personality,
  HealthStatus,
} from '../types'

const API_BASE = '/api'

async function fetchJson<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${url}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options?.headers,
    },
  })
  if (!res.ok) {
    const error = await res.text()
    throw new Error(error || `HTTP ${res.status}`)
  }
  return res.json()
}

export const api = {
  // Projects
  getProjects: () => fetchJson<Project[]>('/projects'),
  getProject: (id: string) => fetchJson<Project>(`/projects/${id}`),
  createProject: (data: CreateProject) =>
    fetchJson<Project>('/projects', { method: 'POST', body: JSON.stringify(data) }),
  updateProject: (id: string, data: Partial<CreateProject>) =>
    fetchJson<Project>(`/projects/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),
  deleteProject: (id: string) =>
    fetchJson<void>(`/projects/${id}`, { method: 'DELETE' }),

  // Problems
  getProblems: (projectId?: string) =>
    fetchJson<Problem[]>(projectId ? `/projects/${projectId}/problems` : '/problems'),
  getProblem: (id: string) => fetchJson<Problem>(`/problems/${id}`),
  createProblem: (projectId: string, data: CreateProblem) =>
    fetchJson<Problem>(`/projects/${projectId}/problems`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  resolveProblem: (id: string, resolution: string) =>
    fetchJson<Problem>(`/problems/${id}/resolve`, {
      method: 'PATCH',
      body: JSON.stringify({ resolution }),
    }),

  // Workflows
  getWorkflows: (projectId?: string) =>
    fetchJson<Workflow[]>(projectId ? `/projects/${projectId}/workflows` : '/workflows'),
  getWorkflow: (id: string) => fetchJson<Workflow>(`/workflows/${id}`),
  runWorkflow: (id: string) =>
    fetchJson<WorkflowRun>(`/workflows/${id}/run`, { method: 'POST' }),
  pauseWorkflow: (id: string) =>
    fetchJson<Workflow>(`/workflows/${id}/pause`, { method: 'POST' }),

  // Decisions
  getDecisions: (projectId: string) =>
    fetchJson<Decision[]>(`/projects/${projectId}/decisions`),
  getDecision: (id: string) => fetchJson<Decision>(`/decisions/${id}`),
  createDecision: (projectId: string, data: CreateDecision) =>
    fetchJson<Decision>(`/projects/${projectId}/decisions`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  decideDecision: (id: string, optionId: string, rationale?: string) =>
    fetchJson<Decision>(`/decisions/${id}/decide`, {
      method: 'POST',
      body: JSON.stringify({ option_id: optionId, rationale }),
    }),

  // Tasks
  getTasks: (projectId: string) => fetchJson<Task[]>(`/projects/${projectId}/tasks`),
  getTask: (id: string) => fetchJson<Task>(`/tasks/${id}`),
  createTask: (projectId: string, data: CreateTask) =>
    fetchJson<Task>(`/projects/${projectId}/tasks`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  updateTask: (id: string, data: Partial<Task>) =>
    fetchJson<Task>(`/tasks/${id}`, { method: 'PATCH', body: JSON.stringify(data) }),

  // Undo
  getUndoStack: () => fetchJson<UndoEntry[]>('/undo/stack'),
  undo: (id: string) => fetchJson<void>(`/undo/${id}`, { method: 'POST' }),
  undoLast: () => fetchJson<void>('/undo/last', { method: 'POST' }),

  // Audit
  getAuditLog: (filters?: AuditFilters) =>
    fetchJson<AuditEntry[]>(
      '/audit' + (filters ? `?${new URLSearchParams(filters as Record<string, string>)}` : '')
    ),

  // Personalities
  getPersonalities: () => fetchJson<Personality[]>('/personalities'),
  setProjectPersonality: (projectId: string, preset: string) =>
    fetchJson<void>(`/projects/${projectId}/personality`, {
      method: 'PUT',
      body: JSON.stringify({ preset }),
    }),

  // Health
  getHealth: () => fetchJson<HealthStatus>('/health'),
}
