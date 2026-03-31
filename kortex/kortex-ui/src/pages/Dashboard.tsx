import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { Activity, AlertCircle, CheckCircle2, Clock } from 'lucide-react'
import { ProjectCard } from '../components/ProjectCard'

export function Dashboard() {
  const { data: projects } = useQuery({
    queryKey: ['projects'],
    queryFn: api.getProjects,
  })
  
  const activeProjects = projects?.filter(p => p.status === 'active') || []
  const { data: problems } = useQuery({
    queryKey: ['problems'],
    queryFn: () => api.getProblems(),
  })
  
  const openProblems = problems?.filter(p => p.status === 'open') || []
  const p1Problems = openProblems.filter(p => p.severity === 'critical')
  
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold text-blue-400">Dashboard</h1>
        <p className="text-gray-400 mt-1">Local Intelligence. Zero Overhead.</p>
      </div>
      
      {/* Stats */}
      <div className="grid grid-cols-4 gap-4">
        <StatCard
          icon={Activity}
          label="Active Projects"
          value={activeProjects.length}
          color="blue"
        />
        <StatCard
          icon={AlertCircle}
          label="Open Problems"
          value={openProblems.length}
          color={p1Problems.length > 0 ? 'red' : 'yellow'}
        />
        <StatCard
          icon={Clock}
          label="Deadlines (7d)"
          value={0}
          color="purple"
        />
        <StatCard
          icon={CheckCircle2}
          label="Workflows Saved"
          value={0}
          color="green"
        />
      </div>
      
      {/* Active Projects */}
      <div>
        <h2 className="text-xl font-semibold mb-4">Active Projects</h2>
        <div className="grid grid-cols-2 gap-4">
          {activeProjects.map(project => (
            <ProjectCard key={project.id} project={project} />
          ))}
        </div>
      </div>
      
      {/* Recent Activity */}
      <div>
        <h2 className="text-xl font-semibold mb-4">Recent Activity</h2>
        <p className="text-gray-500 text-sm">Activity feed coming soon...</p>
      </div>
    </div>
  )
}

function StatCard({ icon: Icon, label, value, color }: {
  icon: typeof Activity
  label: string
  value: number
  color: 'blue' | 'red' | 'yellow' | 'purple' | 'green'
}) {
  const colors = {
    blue: 'bg-blue-600/20 text-blue-400',
    red: 'bg-red-600/20 text-red-400',
    yellow: 'bg-yellow-600/20 text-yellow-400',
    purple: 'bg-purple-600/20 text-purple-400',
    green: 'bg-green-600/20 text-green-400',
  }
  
  return (
    <div className={`p-6 rounded-lg ${colors[color]}`}>
      <Icon className="mb-2" size={24} />
      <div className="text-3xl font-bold">{value}</div>
      <div className="text-sm opacity-75">{label}</div>
    </div>
  )
}
