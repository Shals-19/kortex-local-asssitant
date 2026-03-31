import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { ScrollText, User, Bot, Settings as SettingsIcon, Download } from 'lucide-react'
import { useState } from 'react'
import type { AuditEntry, AuditFilters } from '../types'

export function Audit() {
  const [filters, setFilters] = useState<AuditFilters>({})
  const [limit, setLimit] = useState(50)

  const { data: entries = [], isLoading } = useQuery<AuditEntry[]>({
    queryKey: ['audit', filters, limit],
    queryFn: () => api.getAuditLog({ ...filters, limit }),
  })

  const actorIcons = {
    human: User,
    ai: Bot,
    system: SettingsIcon,
  }

  const actorColors = {
    human: 'text-blue-400',
    ai: 'text-purple-400',
    system: 'text-gray-400',
  }
  
  const exportAuditLog = () => {
    const csvContent = [
      ['Timestamp', 'Actor', 'Action', 'Entity Type', 'Entity ID', 'Project ID'].join(','),
      ...entries.map(e => [
        e.timestamp,
        e.actor,
        e.action,
        e.entity_type,
        e.entity_id,
        e.project_id || ''
      ].join(','))
    ].join('\n')
    
    const blob = new Blob([csvContent], { type: 'text/csv' })
    const url = window.URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `audit-log-${new Date().toISOString()}.csv`
    a.click()
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-3xl font-bold">Audit Log</h1>
        <button className="btn btn-secondary" onClick={exportAuditLog}>
          <Download size={16} className="inline mr-2" />
          Export CSV
        </button>
      </div>
      
      <div className="flex items-center gap-3">
        <select
          className="input w-40"
          value={filters.actor || ''}
          onChange={(e) =>
            setFilters((f) => ({ ...f, actor: e.target.value || undefined }))
          }
        >
          <option value="">All actors</option>
          <option value="human">Human</option>
          <option value="ai">AI</option>
          <option value="system">System</option>
        </select>
        <select
          className="input w-40"
          value={filters.entity_type || ''}
          onChange={(e) =>
            setFilters((f) => ({ ...f, entity_type: e.target.value || undefined }))
          }
        >
          <option value="">All types</option>
          <option value="project">Project</option>
          <option value="problem">Problem</option>
          <option value="workflow">Workflow</option>
          <option value="decision">Decision</option>
          <option value="task">Task</option>
        </select>
        <select
          className="input w-32"
          value={limit}
          onChange={(e) => setLimit(Number(e.target.value))}
        >
          <option value="50">50 entries</option>
          <option value="100">100 entries</option>
          <option value="500">500 entries</option>
          <option value="1000">1000 entries</option>
        </select>
      </div>

      {isLoading ? (
        <div className="text-gray-400">Loading audit log...</div>
      ) : entries.length === 0 ? (
        <div className="card text-center py-12">
          <ScrollText size={48} className="mx-auto text-gray-600 mb-4" />
          <h3 className="text-lg font-medium text-gray-300 mb-2">No audit entries</h3>
          <p className="text-gray-500">All actions will be logged here</p>
        </div>
      ) : (
        <div className="space-y-2">
          {entries.map((entry) => {
            const ActorIcon = actorIcons[entry.actor]
            return (
              <div
                key={entry.id}
                className="card-hover flex items-center gap-4"
              >
                <ActorIcon size={18} className={actorColors[entry.actor]} />

                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-medium">{entry.action}</span>
                    <span className="badge-gray text-xs">{entry.entity_type}</span>
                  </div>
                  <div className="text-sm text-gray-400 truncate">
                    {entry.entity_id}
                  </div>
                </div>

                <div className="text-right text-xs text-gray-500">
                  <div>{new Date(entry.timestamp).toLocaleDateString()}</div>
                  <div>{new Date(entry.timestamp).toLocaleTimeString()}</div>
                </div>

                <div className={`badge-${entry.actor === 'human' ? 'blue' : entry.actor === 'ai' ? 'purple' : 'gray'}`}>
                  {entry.actor}
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
