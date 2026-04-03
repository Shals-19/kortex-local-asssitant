import type {
  Project,
  CreateProject,
  Problem,
  CreateProblem,
  Workflow,
  CreateWorkflow,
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

// Generic fetch helper
async function fetchJson<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {   // ✅ FIXED HERE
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
  getProjects: () => fetchJson<Project[]>('/api/projects'),
  getProject: (id: string) => fetchJson<Project>(`/api/projects/${id}`),
  createProject: (data: CreateProject) =>
    fetchJson<Project>('/api/projects', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  updateProject: (id: string, data: Partial<CreateProject>) =>
    fetchJson<Project>(`/api/projects/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    }),
  deleteProject: (id: string) =>
    fetchJson<void>(`/api/projects/${id}`, { method: 'DELETE' }),

  // Problems
  getProblems: (projectId?: string) =>
    fetchJson<Problem[]>(
      projectId ? `/api/projects/${projectId}/problems` : '/api/problems'
    ),
  getProblem: (id: string) => fetchJson<Problem>(`/api/problems/${id}`),
  createProblem: (projectId: string, data: CreateProblem) =>
    fetchJson<Problem>(`/api/projects/${projectId}/problems`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  resolveProblem: (id: string, resolution: string) =>
    fetchJson<Problem>(`/api/problems/${id}/resolve`, {
      method: 'PATCH',
      body: JSON.stringify({ resolution }),
    }),

  // Workflows
  getWorkflows: (projectId?: string) =>
    fetchJson<Workflow[]>(
      projectId ? `/api/projects/${projectId}/workflows` : '/api/workflows'
    ),
  getWorkflow: (id: string) => fetchJson<Workflow>(`/api/workflows/${id}`),
  createWorkflow: (projectId: string | null | undefined, data: CreateWorkflow) =>
    fetchJson<Workflow>(
      projectId ? `/api/projects/${projectId}/workflows` : '/api/workflows',
      {
        method: 'POST',
        body: JSON.stringify(data),
      }
    ),
  runWorkflow: (id: string) =>
    fetchJson<WorkflowRun>(`/api/workflows/${id}/run`, { method: 'POST' }),
  pauseWorkflow: (id: string) =>
    fetchJson<Workflow>(`/api/workflows/${id}/pause`, { method: 'POST' }),

  // Decisions
  getDecisions: (projectId: string) =>
    fetchJson<Decision[]>(`/api/projects/${projectId}/decisions`),
  getDecision: (id: string) => fetchJson<Decision>(`/api/decisions/${id}`),
  createDecision: (projectId: string, data: CreateDecision) =>
    fetchJson<Decision>(`/api/projects/${projectId}/decisions`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  decideDecision: (id: string, optionId: string, rationale?: string) =>
    fetchJson<Decision>(`/api/decisions/${id}/decide`, {
      method: 'POST',
      body: JSON.stringify({ option_id: optionId, rationale }),
    }),

  // Tasks
  getTasks: (projectId: string) =>
    fetchJson<Task[]>(`/api/projects/${projectId}/tasks`),
  getTask: (id: string) => fetchJson<Task>(`/api/tasks/${id}`),
  createTask: (projectId: string, data: CreateTask) =>
    fetchJson<Task>(`/api/projects/${projectId}/tasks`, {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  updateTask: (id: string, data: Partial<Task>) =>
    fetchJson<Task>(`/api/tasks/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    }),

  // Undo
  getUndoStack: () => fetchJson<UndoEntry[]>('/api/undo/stack'),
  undo: (id: string) => fetchJson<void>(`/api/undo/${id}`, { method: 'POST' }),
  undoLast: () => fetchJson<void>('/api/undo/last', { method: 'POST' }),

  // Audit
  getAuditLog: (filters?: AuditFilters) =>
    fetchJson<AuditEntry[]>(
      '/api/audit' +
        (filters
          ? `?${new URLSearchParams(filters as Record<string, string>)}`
          : '')
    ),

  // Personalities
  getPersonalities: () => fetchJson<Personality[]>('/api/personalities'),
  setProjectPersonality: (projectId: string, preset: string) =>
    fetchJson<void>(`/api/projects/${projectId}/personality`, {
      method: 'PUT',
      body: JSON.stringify({ preset }),
    }),

  // Health
  getHealth: () => fetchJson<HealthStatus>('/api/health'),

  // OS Actions
  openFolder: (path: string) =>
    fetchJson<void>('/api/os/open', {
      method: 'POST',
      body: JSON.stringify({ path }),
    }),
}