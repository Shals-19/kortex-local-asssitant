// Project
export interface Project {
  id: string
  name: string
  description: string
  status: 'active' | 'paused' | 'completed' | 'archived'
  personality: string
  path: string
  created_at: string
  updated_at: string
}

export interface CreateProject {
  name: string
  description?: string
  personality?: string
  path: string
  paths?: string[]
}

// Problem
export interface Problem {
  id: string
  project_id: string
  title: string
  description: string
  severity: 'critical' | 'high' | 'medium' | 'low'
  status: 'open' | 'investigating' | 'resolved' | 'wont_fix'
  resolution?: string
  context?: Record<string, unknown>
  created_at: string
  updated_at: string
  resolved_at?: string
}

export interface CreateProblem {
  title: string
  description: string
  severity?: Problem['severity']
  context?: Record<string, unknown>
}

// Workflow
export interface Workflow {
  id: string
  project_id: string
  name: string
  description: string
  trigger: 'manual' | 'scheduled' | 'event'
  schedule?: string
  steps: WorkflowStep[]
  status: 'idle' | 'running' | 'paused' | 'completed' | 'failed' | 'active' | 'disabled'
  last_run?: string
  created_at: string
}

export interface WorkflowStep {
  id: string
  name: string
  action: string
  params?: Record<string, unknown>
  condition?: string
}

export interface CreateWorkflow {
  name: string
  description?: string
  trigger?: 'manual' | 'scheduled' | 'event'
  steps: WorkflowStep[]
}

export interface WorkflowRun {
  id: string
  workflow_id: string
  status: 'pending' | 'running' | 'completed' | 'failed'
  started_at: string
  completed_at?: string
  result?: Record<string, unknown>
  error?: string
}

export interface AssistantCommandResponse {
  status: 'success' | 'approval_required' | 'noop' | 'error'
  message: string
  action?: string
  project_id?: string
  workflow_id?: string
  request_id?: string
  details?: Record<string, unknown>
}

export interface PermissionResponse {
  request_id: string
  approved: boolean
  scope: string
  approved_at: string
  approved_by: string
}

// Decision
export interface Decision {
  id: string
  project_id: string
  title: string
  description: string
  context: string
  options: DecisionOption[]
  selected_option?: string
  rationale?: string
  status: 'pending' | 'decided' | 'implemented' | 'reverted'
  decided_by?: 'human' | 'ai'
  created_at: string
  decided_at?: string
}

export interface DecisionOption {
  id: string
  title: string
  description: string
  pros: string[]
  cons: string[]
  risk_level: 'low' | 'medium' | 'high'
}

export interface CreateDecision {
  title: string
  description: string
  context?: string
  options?: Omit<DecisionOption, 'id'>[]
}

// Task
export interface Task {
  id: string
  project_id: string
  title: string
  description: string
  status: 'todo' | 'in_progress' | 'blocked' | 'review' | 'done'
  priority: 'urgent' | 'high' | 'medium' | 'low'
  assignee?: 'human' | 'ai'
  parent_id?: string
  subtasks?: Task[]
  dependencies?: string[]
  due_date?: string
  created_at: string
  updated_at: string
  completed_at?: string
}

export interface CreateTask {
  title: string
  description?: string
  priority?: Task['priority']
  assignee?: Task['assignee']
  parent_id?: string
  due_date?: string
}

// Undo
export interface UndoEntry {
  id: string
  description: string
  entity_type: string
  entity_id: string
  action: 'create' | 'update' | 'delete'
  previous_state?: Record<string, unknown>
  timestamp: string
}

// Audit
export interface AuditEntry {
  id: string
  timestamp: string
  action: string
  entity_type: string
  entity_id: string
  actor: 'human' | 'ai' | 'system'
  details?: Record<string, unknown>
  project_id?: string
}

export interface AuditFilters {
  project_id?: string
  entity_type?: string
  actor?: string
  since?: string
  until?: string
  limit?: number
}

// Personality
export interface Personality {
  id: string
  name: string
  description: string
  traits: {
    autonomy: number
    risk_tolerance: number
    verbosity: number
    proactivity: number
  }
  rules: string[]
}

// Health
export interface HealthStatus {
  status: 'healthy' | 'degraded' | 'unhealthy'
  version: string
  uptime: number
  services: {
    name: string
    status: 'up' | 'down'
    latency_ms?: number
  }[]
}

// WebSocket Events
export type WebSocketEventType = 
  | 'project.updated'
  | 'problem.created'
  | 'problem.resolved'
  | 'workflow.started'
  | 'workflow.completed'
  | 'decision.pending'
  | 'decision.decided'
  | 'task.created'
  | 'task.updated'
  | 'undo.available'
