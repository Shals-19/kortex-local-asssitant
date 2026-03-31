import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { Workflow as WorkflowIcon, Play, Clock, Pause } from 'lucide-react'
import type { Workflow } from '../types'
import { useState } from 'react'

export function Workflows() {
  const queryClient = useQueryClient()
  const [filter, setFilter] = useState<'all' | 'active' | 'paused'>('all')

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
        <button className="btn btn-primary">
          <WorkflowIcon size={16} className="inline mr-2" />
          Create Workflow
        </button>
      </div>
      
      <div className="flex gap-2">
        <button 
          onClick={() => setFilter('all')}
          className={`btn ${filter === 'all' ? 'btn-primary' : 'btn-secondary'}`}
        >
          All
        </button>
        <button 
          onClick={() => setFilter('active')}
          className={`btn ${filter === 'active' ? 'btn-primary' : 'btn-secondary'}`}
        >
          Active
        </button>
        <button 
          onClick={() => setFilter('paused')}
          className={`btn ${filter === 'paused' ? 'btn-primary' : 'btn-secondary'}`}
        >
          Paused
        </button>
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
          <button className="btn btn-primary">Create First Workflow</button>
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
  const statusColors = {
    active: 'text-green-400',
    paused: 'text-yellow-400',
    disabled: 'text-gray-400',
  }

  const triggerIcons = {
    manual: Play,
    scheduled: Clock,
    event: WorkflowIcon,
  }

  const TriggerIcon = triggerIcons[workflow.trigger]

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
              <span className={statusColors[workflow.status]}>{workflow.status}</span>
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
            <button
              className="btn btn-ghost btn-sm"
              onClick={onPause}
            >
              <Pause size={14} className="mr-1" />
              Pause
            </button>
          )}
        </div>
      </div>

      <p className="text-sm text-gray-400 mb-4">{workflow.description}</p>

      {/* Steps Preview */}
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
