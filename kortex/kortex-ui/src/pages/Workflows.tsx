import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { Workflow as WorkflowIcon, Play, Clock, Plus } from 'lucide-react'
import type { Project, Workflow, CreateWorkflow } from '../types'
import { useState } from 'react'

export function Workflows() {
  const queryClient = useQueryClient()
  const [projectId, setProjectId] = useState<string>('')
  const [filter, setFilter] = useState<'all' | 'active' | 'paused'>('all')
  const [showCreate, setShowCreate] = useState(false)
  // FIX 1: Track which specific workflow is being run
  const [runningWorkflowId, setRunningWorkflowId] = useState<string | null>(null)
  // FIX 2: Track run errors to show user feedback
  const [runError, setRunError] = useState<string | null>(null)

  const { data: projects = [] } = useQuery<Project[]>({
    queryKey: ['projects'],
    queryFn: () => api.getProjects(),
  })

  const { data: workflows = [], isLoading } = useQuery<Workflow[]>({
    queryKey: ['workflows', projectId],
    queryFn: () => api.getWorkflows(projectId),
    enabled: !!projectId,
  })

  // FIX 3: Added onError handler so failures aren't silent
  const runMutation = useMutation({
    mutationFn: (id: string) => {
      setRunningWorkflowId(id)
      return api.runWorkflow(id)
    },
    onSuccess: () => {
      setRunningWorkflowId(null)
      setRunError(null)
      queryClient.invalidateQueries({ queryKey: ['workflows', projectId] })
    },
    onError: (err: any) => {
      setRunningWorkflowId(null)
      setRunError(err?.message ?? 'Failed to run workflow. Please try again.')
    },
  })

  const filteredWorkflows = workflows.filter((w: Workflow) => {
    if (filter === 'active') return w.status !== 'paused'
    if (filter === 'paused') return w.status === 'paused'
    return true
  })

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <h1 className="text-3xl font-bold">Workflows</h1>
          <p className="text-sm text-gray-500 mt-1">
            Select a project to list and create project workflows.
          </p>
        </div>

        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <select
            className="input w-full sm:w-72"
            value={projectId}
            onChange={(e) => {
              setProjectId(e.target.value)
              setRunError(null)
            }}
          >
            <option value="">Select a project</option>
            {projects.map((project) => (
              <option key={project.id} value={project.id}>
                {project.name}
              </option>
            ))}
          </select>
          <button
            className="btn btn-primary"
            disabled={!projectId}
            onClick={() => setShowCreate(true)}
          >
            <Plus size={16} className="inline mr-2" />
            Create Workflow
          </button>
        </div>
      </div>

      {/* FIX 4: Show run-level errors inline above the list */}
      {runError && (
        <div className="bg-red-500/10 text-red-400 p-3 rounded text-sm">
          {runError}
          <button
            className="ml-3 underline text-red-300"
            onClick={() => setRunError(null)}
          >
            Dismiss
          </button>
        </div>
      )}

      <div className="flex gap-2">
        {(['all', 'active', 'paused'] as const).map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            // FIX 5: Consistent btn base class for all filter buttons
            className={`btn ${filter === f ? 'btn-primary' : 'btn-secondary'}`}
            disabled={!projectId}
          >
            {f.charAt(0).toUpperCase() + f.slice(1)}
          </button>
        ))}
      </div>

      {!projectId ? (
        <div className="card text-center py-12">
          <WorkflowIcon size={48} className="mx-auto text-gray-600 mb-4" />
          <h3 className="text-lg font-medium text-gray-300 mb-2">Select a project</h3>
          <p className="text-gray-500 mb-4">
            Workflows are created inside a project. Pick a project above to continue.
          </p>
        </div>
      ) : isLoading ? (
        <div className="text-gray-400">Loading workflows...</div>
      ) : filteredWorkflows.length === 0 ? (
        <div className="card text-center py-12">
          <WorkflowIcon size={48} className="mx-auto text-gray-600 mb-4" />
          <h3 className="text-lg font-medium text-gray-300 mb-2">No workflows yet</h3>
          <p className="text-gray-500 mb-4">
            Automate your development tasks with workflows
          </p>
          <button
            className="btn btn-primary"
            onClick={() => setShowCreate(true)}
            disabled={!projectId}
          >
            Create First Workflow
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {filteredWorkflows.map((workflow) => (
            <WorkflowCard
              key={workflow.id}
              workflow={workflow}
              onRun={() => runMutation.mutate(workflow.id)}
              // FIX 6: Only mark THIS specific workflow as running, not all of them
              isRunning={runningWorkflowId === workflow.id}
            />
          ))}
        </div>
      )}

      {showCreate && (
        <CreateWorkflowModal
          projectId={projectId}
          onClose={() => setShowCreate(false)}
          onSuccess={() => {
            setShowCreate(false)
            queryClient.invalidateQueries({ queryKey: ['workflows', projectId] })
          }}
        />
      )}
    </div>
  )
}

function CreateWorkflowModal({
  projectId,
  onClose,
  onSuccess,
}: {
  projectId: string
  onClose: () => void
  onSuccess: () => void
}) {
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [error, setError] = useState<string | null>(null)

  const createMutation = useMutation({
    mutationFn: (data: CreateWorkflow) => api.createWorkflow(projectId, data),
    onSuccess: () => onSuccess(),
    onError: (err: any) => {
      setError(err?.message ?? 'Failed to create workflow. Please try again.')
    },
  })

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    if (!name.trim()) return

    createMutation.mutate({
      name: name.trim(),
      description: description.trim() || undefined,
      trigger: 'manual',
      steps: [
        {
          id: crypto.randomUUID(),
          name: 'Echo Step',
          action: 'echo',
          params: { message: 'Hello from Kortex' },
        },
      ],
    })
  }

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
      <div className="card w-full max-w-md mx-4">
        <h2 className="text-lg font-semibold mb-4">Create New Workflow</h2>
        {/* FIX 7: Use onSubmit on the form, not a plain div */}
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="label">Workflow Name</label>
            <input
              type="text"
              className="input"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g., Code Review Automation"
              autoFocus
            />
          </div>
          <div>
            <label className="label">Description (optional)</label>
            <textarea
              className="input resize-none"
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="What does this workflow do?"
            />
          </div>

          {error && (
            <div className="bg-red-500/10 text-red-400 p-3 rounded text-sm text-center">
              {error}
            </div>
          )}

          <div className="bg-blue-500/10 text-blue-400 p-3 rounded text-sm text-center">
            Currently creates a basic default 'Echo' workflow step. Advanced
            Workflow UI Builder coming soon!
          </div>

          <div className="flex justify-end gap-3 pt-2">
            {/* FIX 8: Added missing "btn" base class to both buttons */}
            <button
              type="button"
              className="btn btn-ghost"
              onClick={onClose}
              disabled={createMutation.isPending}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={!name.trim() || createMutation.isPending}
            >
              {createMutation.isPending ? 'Creating...' : 'Create Workflow'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

function WorkflowCard({
  workflow,
  onRun,
  isRunning,
}: {
  workflow: Workflow
  onRun: () => void
  isRunning: boolean
}) {
  const statusColors: Record<string, string> = {
    active: 'text-green-400',
    idle: 'text-green-400',
    running: 'text-green-400',
    paused: 'text-yellow-400',
    completed: 'text-blue-400',
    failed: 'text-red-400',
    disabled: 'text-gray-400',
  }

  const triggerIcons = {
    manual: Play,
    scheduled: Clock,
    event: WorkflowIcon,
  }

  const TriggerIcon = triggerIcons[workflow.trigger] ?? WorkflowIcon

  return (
    <div className="card">
      <div className="flex items-start justify-between mb-4">
        <div className="flex items-center gap-3">
          <div className="p-2 rounded-lg bg-purple-500/20">
            <WorkflowIcon size={20} className="text-purple-400" />
          </div>
          <div>
            <h3 className="font-medium">{workflow.name}</h3>
            <div className="flex items-center gap-2 text-xs">
              <TriggerIcon size={12} className="text-gray-400" />
              <span className="text-gray-400">{workflow.trigger}</span>
              <span className={statusColors[workflow.status] ?? 'text-gray-400'}>
                {workflow.status === 'idle' ? 'active' : workflow.status}
              </span>
            </div>
          </div>
        </div>

        <div className="flex gap-2">
          <button
            className="btn btn-ghost btn-sm"
            onClick={onRun}
            // FIX 9: Disable only while THIS card's run is in progress
            disabled={isRunning || workflow.status === 'paused'}
          >
            {/* FIX 10: Show spinner while running */}
            {isRunning ? (
              <span className="inline-block w-3 h-3 border-2 border-current border-t-transparent rounded-full animate-spin mr-1" />
            ) : (
              <Play size={14} className="mr-1" />
            )}
            {isRunning ? 'Running...' : 'Run'}
          </button>
        </div>
      </div>

      <p className="text-sm text-gray-400 mb-4">{workflow.description}</p>

      <div className="bg-gray-800/50 rounded-lg p-3">
        <div className="text-xs text-gray-500 mb-2">
          {workflow.steps.length} step{workflow.steps.length !== 1 ? 's' : ''}
        </div>
        <div className="flex items-center gap-2 overflow-x-auto">
          {workflow.steps.slice(0, 4).map((step) => (
            <div
              key={step.id}
              className="flex-shrink-0 px-2 py-1 bg-gray-700 rounded text-xs"
            >
              {step.name}
            </div>
          ))}
          {workflow.steps.length > 4 && (
            <div className="text-xs text-gray-500">
              +{workflow.steps.length - 4} more
            </div>
          )}
        </div>
      </div>

      {workflow.last_run && (
        <div className="mt-3 text-xs text-gray-500">
          Last run: {new Date(workflow.last_run).toLocaleString()}
        </div>
      )}
    </div>
  )
}