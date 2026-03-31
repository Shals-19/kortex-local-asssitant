import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { FileCheck, ThumbsUp, ThumbsDown, Clock, Check, Undo } from 'lucide-react'
import type { Decision } from '../types'
import { useState } from 'react'

export function Decisions() {
  const [projectId, setProjectId] = useState<string>('')
  const [filter, setFilter] = useState<'all' | 'pending' | 'decided'>('all')
  const queryClient = useQueryClient()

  const { data: projects = [] } = useQuery({
    queryKey: ['projects'],
    queryFn: () => api.getProjects(),
  })

  const { data: decisions = [], isLoading } = useQuery<Decision[]>({
    queryKey: ['decisions', projectId],
    queryFn: () => api.getDecisions(projectId),
    enabled: !!projectId,
  })
  
  const decideMutation = useMutation({
    mutationFn: ({ id, optionId, rationale }: { id: string; optionId: string; rationale?: string }) => 
      api.decideDecision(id, optionId, rationale),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['decisions'] }),
  })
  
  const filteredDecisions = decisions.filter((d: Decision) => {
    if (filter === 'pending') return d.status === 'pending'
    if (filter === 'decided') return d.status !== 'pending'
    return true
  })

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-bold">Decision Log</h1>
        <div className="flex gap-3">
          <select
            className="input w-64"
            value={projectId}
            onChange={(e) => setProjectId(e.target.value)}
          >
            <option value="">Select a project</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <button className="btn btn-primary">Log Decision</button>
        </div>
      </div>
      
      {projectId && (
        <div className="flex gap-2">
          <button 
            onClick={() => setFilter('all')}
            className={`btn ${filter === 'all' ? 'btn-primary' : 'btn-secondary'}`}
          >
            All
          </button>
          <button 
            onClick={() => setFilter('pending')}
            className={`btn ${filter === 'pending' ? 'btn-primary' : 'btn-secondary'}`}
          >
            Pending
          </button>
          <button 
            onClick={() => setFilter('decided')}
            className={`btn ${filter === 'decided' ? 'btn-primary' : 'btn-secondary'}`}
          >
            Decided
          </button>
        </div>
      )}

      {!projectId ? (
        <div className="card text-center py-12">
          <FileCheck size={48} className="mx-auto text-gray-600 mb-4" />
          <h3 className="text-lg font-medium text-gray-300 mb-2">Select a project</h3>
          <p className="text-gray-500">Choose a project to view its decisions</p>
        </div>
      ) : isLoading ? (
        <div className="text-gray-400">Loading decisions...</div>
      ) : filteredDecisions.length === 0 ? (
        <div className="card text-center py-12">
          <FileCheck size={48} className="mx-auto text-gray-600 mb-4" />
          <h3 className="text-lg font-medium text-gray-300 mb-2">No decisions yet</h3>
          <p className="text-gray-500">
            Decisions made by you or the AI will appear here
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {filteredDecisions.map((decision: Decision) => (
            <DecisionCard key={decision.id} decision={decision} onDecide={decideMutation.mutate} />
          ))}
        </div>
      )}
    </div>
  )
}

function DecisionCard({ decision, onDecide }: { 
  decision: Decision
  onDecide: (params: { id: string; optionId: string; rationale?: string }) => void
}) {
  const [expanded, setExpanded] = useState(false)

  const statusIcons = {
    pending: Clock,
    decided: Check,
    implemented: Check,
    reverted: Undo,
  }

  const statusColors = {
    pending: 'text-yellow-400',
    decided: 'text-blue-400',
    implemented: 'text-green-400',
    reverted: 'text-red-400',
  }

  const StatusIcon = statusIcons[decision.status]

  return (
    <div className="card">
      <div className="flex items-start justify-between">
        <div className="flex items-start gap-3">
          <StatusIcon size={20} className={statusColors[decision.status]} />
          <div>
            <h3 className="font-medium">{decision.title}</h3>
            <p className="text-sm text-gray-400 mt-1">{decision.description}</p>
            {decision.context && (
              <p className="text-xs text-gray-500 mt-1">{decision.context}</p>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2">
          {decision.decided_by && (
            <span className="badge-gray text-xs">
              by {decision.decided_by}
            </span>
          )}
          <span className={`badge-${decision.status === 'pending' ? 'yellow' : decision.status === 'implemented' ? 'green' : 'blue'}`}>
            {decision.status}
          </span>
        </div>
      </div>

      {decision.options.length > 0 && (
        <div className="mt-4">
          <button
            className="text-sm text-gray-400 hover:text-white"
            onClick={() => setExpanded(!expanded)}
          >
            {expanded ? 'Hide' : 'Show'} {decision.options.length} options
          </button>

          {expanded && (
            <div className="mt-3 grid gap-3">
              {decision.options.map((option) => (
                <div
                  key={option.id}
                  className={`p-3 rounded-lg border ${
                    decision.selected_option === option.id
                      ? 'border-blue-500 bg-blue-500/10'
                      : 'border-gray-700 bg-gray-800/50'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <h4 className="font-medium text-sm">{option.title}</h4>
                    <div className="flex items-center gap-2">
                      <span
                        className={`badge-${
                          option.risk_level === 'low'
                            ? 'green'
                            : option.risk_level === 'medium'
                            ? 'yellow'
                            : 'red'
                        }`}
                      >
                        {option.risk_level} risk
                      </span>
                      {decision.status === 'pending' && (
                        <button
                          className="btn btn-sm btn-primary"
                          onClick={() => {
                            const rationale = prompt('Why did you choose this option?')
                            onDecide({ id: decision.id, optionId: option.id, rationale: rationale || undefined })
                          }}
                        >
                          Choose
                        </button>
                      )}
                    </div>
                  </div>
                  <p className="text-xs text-gray-400 mt-1">{option.description}</p>

                  <div className="mt-2 grid grid-cols-2 gap-2 text-xs">
                    <div>
                      <div className="text-green-400 flex items-center gap-1 mb-1">
                        <ThumbsUp size={12} /> Pros
                      </div>
                      <ul className="text-gray-400 space-y-0.5">
                        {option.pros.map((pro, i) => (
                          <li key={i}>• {pro}</li>
                        ))}
                      </ul>
                    </div>
                    <div>
                      <div className="text-red-400 flex items-center gap-1 mb-1">
                        <ThumbsDown size={12} /> Cons
                      </div>
                      <ul className="text-gray-400 space-y-0.5">
                        {option.cons.map((con, i) => (
                          <li key={i}>• {con}</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {decision.rationale && (
        <div className="mt-4 p-3 bg-gray-800/50 rounded-lg">
          <div className="text-xs text-gray-500 mb-1">Rationale</div>
          <p className="text-sm text-gray-300">{decision.rationale}</p>
        </div>
      )}

      <div className="mt-4 text-xs text-gray-500">
        Created: {new Date(decision.created_at).toLocaleString()}
        {decision.decided_at && (
          <> • Decided: {new Date(decision.decided_at).toLocaleString()}</>
        )}
      </div>
    </div>
  )
}
