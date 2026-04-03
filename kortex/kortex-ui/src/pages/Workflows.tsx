import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { Workflow as WorkflowIcon, Play, Clock, Pause, Plus } from 'lucide-react'
import type { Workflow, CreateWorkflow } from '../types'
import { useState } from 'react'

export function Workflows() {
  const queryClient = useQueryClient()
  const [filter, setFilter] = useState<'all' | 'active' | 'paused'>('all')
  const [showCreate, setShowCreate] = useState(false)

  const { data: workflows = [], isLoading } = useQuery<Workflow[]>({
    queryKey: ['workflows'],
    queryFn: () => api.getWorkflows(),
  })

  const runMutation = useMutation({
    mutationFn: (id: string) => api.runWorkflow(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['workflows'] })
    },
  })

  const pauseMutation = useMutation({
    mutationFn: (id: string) => api.pauseWorkflow(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['workflows'] })
    },
  })

  const filteredWorkflows = workflows.filter((w: Workflow) => {
    if (filter === 'active') return w.status === 'active'
    if (filter === 'paused') return w.status === 'paused'
    return true
  })

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-bold">Workflows</h1>
        <button className="btn btn-primary" onClick={() => setShowCreate(true)}>
          <Plus size={16} className="inline mr-2" />
          Create Workflow
        </button>
      </div>

      <div className="flex gap-2">
        {(['all', 'active', 'paused'] as const).map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className={`btn ${filter === f ? 'btn-primary' : 'btn-secondary'}`}
          >
            {f.charAt(0).toUpperCase() + f.slice(1)}
          </button>
        ))}
      </div>

      {isLoading ? (
        <div className="text-gray-400">Loading workflows...</div>
      ) : filteredWorkflows.length === 0 ? (
        <div className="card text-center py-12">
          <WorkflowIcon size={48} className="mx-auto text-gray-600 mb-4" />
          <h3 className="text-lg font-medium text-gray-300 mb-2">No workflows yet</h3>
          <p className="text-gray-500 mb-4">
            Automate your development tasks with workflows
          </p>
          <button className="btn btn-primary" onClick={() => setShowCreate(true)}>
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
              onPause={() => pauseMutation.mutate(workflow.id)}
              isRunning={runMutation.isPending}
            />
          ))}
        </div>
      )}

      {showCreate && (
        <CreateWorkflowModal
          onClose={() => setShowCreate(false)}
          onSuccess={() => {
            setShowCreate(false)
            queryClient.invalidateQueries({ queryKey: ['workflows'] })
          }}
        />
      )}
    </div>
  )
}

function CreateWorkflowModal({
  onClose,
  onSuccess,
}: {
  onClose: () => void
  onSuccess: () => void
}) {
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [error, setError] = useState<string | null>(null)

  // FIX: Removed the erroneous `null` first argument.
  // api.createWorkflow should only receive the workflow data object.
  const createMutation = useMutation({
    mutationFn: (data: CreateWorkflow) => api.createWorkflow(undefined, data),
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
            <button type="button" className="btn-ghost" onClick={onClose}>
              Cancel
            </button>
            <button
              type="submit"
              className="btn-primary"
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
  onPause,
  isRunning,
}: {
  workflow: Workflow
  onRun: () => void
  onPause: () => void
  isRunning: boolean
}) {
  const statusColors: Record<string, string> = {
    active: 'text-green-400',
    paused: 'text-yellow-400',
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
                {workflow.status}
              </span>
            </div>
          </div>
        </div>

        <div className="flex gap-2">
          <button
            className="btn btn-ghost btn-sm"
            onClick={onRun}
            disabled={isRunning || workflow.status !== 'active'}
          >
            <Play size={14} className="mr-1" />
            Run
          </button>
          {workflow.status === 'active' && (
            <button className="btn btn-ghost btn-sm" onClick={onPause}>
              <Pause size={14} className="mr-1" />
              Pause
            </button>
          )}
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
