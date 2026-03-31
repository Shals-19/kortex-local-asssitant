import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { AlertCircle, CheckCircle2 } from 'lucide-react'
import { useState } from 'react'

export function Problems() {
  const [filter, setFilter] = useState<'open' | 'all'>('open')
  const queryClient = useQueryClient()
  
  const { data: problems } = useQuery({
    queryKey: ['problems', filter],
    queryFn: () => api.getProblems(),
  })
  
  const resolveMutation = useMutation({
    mutationFn: ({ id, resolution }: { id: string; resolution: string }) => api.resolveProblem(id, resolution),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['problems'] }),
  })
  
  const filteredProblems = filter === 'open' 
    ? problems?.filter(p => p.status === 'open')
    : problems
  
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-bold">Problems</h1>
        <button className="btn btn-primary">Log Problem</button>
      </div>
      
      <div className="flex gap-2">
        <button 
          onClick={() => setFilter('open')}
          className={`btn ${filter === 'open' ? 'btn-primary' : 'btn-secondary'}`}
        >
          Open
        </button>
        <button 
          onClick={() => setFilter('all')}
          className={`btn ${filter === 'all' ? 'btn-primary' : 'btn-secondary'}`}
        >
          All
        </button>
      </div>
      
      <div className="space-y-3">
        {filteredProblems?.map(problem => (
          <ProblemCard key={problem.id} problem={problem} onResolve={resolveMutation.mutate} />
        ))}
      </div>
    </div>
  )
}

function ProblemCard({ problem, onResolve }: { 
  problem: any
  onResolve: (params: { id: string; resolution: string }) => void 
}) {
  const priorityColors = {
    critical: 'bg-red-600/20 text-red-400 border-red-600',
    high: 'bg-yellow-600/20 text-yellow-400 border-yellow-600',
    medium: 'bg-blue-600/20 text-blue-400 border-blue-600',
    low: 'bg-gray-600/20 text-gray-400 border-gray-600',
  }
  
  return (
    <div className="card">
      <div className="flex items-start justify-between">
        <div className="flex-1">
          <div className="flex items-center gap-3 mb-2">
            <AlertCircle size={20} className="text-yellow-400" />
            <h3 className="font-semibold">{problem.title}</h3>
            <span className={`text-xs px-2 py-1 rounded border ${priorityColors[problem.severity as keyof typeof priorityColors]}`}>
              {problem.severity}
            </span>
          </div>
          
          {problem.description && (
            <p className="text-sm text-gray-400 mb-3">{problem.description}</p>
          )}
          
          {problem.context && (
            <details className="text-xs text-gray-500">
              <summary className="cursor-pointer">Context</summary>
              <pre className="mt-2 p-2 bg-gray-950 rounded overflow-x-auto">{JSON.stringify(problem.context, null, 2)}</pre>
            </details>
          )}
        </div>
        
        {problem.status === 'open' && (
          <button
            onClick={() => {
              const resolution = prompt('Resolution notes:')
              if (resolution) {
                onResolve({ id: problem.id, resolution })
              }
            }}
            className="btn btn-sm btn-success"
          >
            <CheckCircle2 size={16} />
            Resolve
          </button>
        )}
      </div>
    </div>
  )
}
