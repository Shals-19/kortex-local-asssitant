import { Project } from '../types'
import { FolderKanban, AlertCircle } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'

export function ProjectCard({ project }: { project: Project }) {
  const { data: problems = [] } = useQuery({
    queryKey: ['problems', project.id],
    queryFn: () => api.getProblems(project.id),
  })
  
  const openProblems = problems.filter(p => p.status === 'open' || p.status === 'investigating')
  const p1Problems = openProblems.filter(p => p.severity === 'critical')
    
  return (
    <Link 
      to={`/projects/${project.id}`}
      className="block p-6 rounded-lg bg-gray-900 border border-gray-800 hover:border-blue-600 transition-colors"
    >
      <div className="flex items-start justify-between mb-4">
        <div className="flex items-center gap-3">
          <FolderKanban className="text-blue-400" size={24} />
          <div>
            <h3 className="text-lg font-semibold">{project.name}</h3>
            <p className="text-sm text-gray-500">{project.description}</p>
          </div>
        </div>
        <StatusBadge status={project.status} />
      </div>
      
      {openProblems.length > 0 && (
        <div className="flex items-center gap-2 text-yellow-400 mb-2">
          <AlertCircle size={16} />
          <span className="text-sm">{openProblems.length} open problem{openProblems.length !== 1 ? 's' : ''}</span>
          {p1Problems.length > 0 && (
            <span className="text-xs bg-red-600/20 text-red-400 px-2 py-0.5 rounded">
              {p1Problems.length} P1
            </span>
          )}
        </div>
      )}
      
      <div className="flex items-center justify-between text-sm text-gray-500 mt-4">
        <span>Created: {new Date(project.created_at).toLocaleDateString()}</span>
        <button 
          className="btn btn-secondary py-1 px-2 text-xs"
          onClick={(e) => {
            e.preventDefault();
            e.stopPropagation();
            api.openFolder(project.path);
          }}
        >
          Open Location
        </button>
      </div>
    </Link>
  )
}

function StatusBadge({ status }: { status: string }) {
  const colors = {
    active: 'bg-green-600/20 text-green-400',
    paused: 'bg-yellow-600/20 text-yellow-400',
    completed: 'bg-blue-600/20 text-blue-400',
    archived: 'bg-gray-600/20 text-gray-400',
  }
  return (
    <span className={`text-xs px-2 py-1 rounded ${colors[status as keyof typeof colors] || colors.active}`}>
      {status}
    </span>
  )
}
