import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { Activity, AlertCircle, CheckCircle2, Clock } from 'lucide-react'
import { ProjectCard } from '../components/ProjectCard'
import { useState, useEffect } from 'react'

export function Dashboard() {
  const { data: projects } = useQuery({
    queryKey: ['projects'],
    queryFn: api.getProjects,
  })

  const activeProjects = projects?.filter((p) => p.status === 'active') || []

  const { data: problems } = useQuery({
    queryKey: ['problems'],
    queryFn: () => api.getProblems(),
  })

  const openProblems = problems?.filter((p) => p.status === 'open') || []
  const p1Problems = openProblems.filter((p) => p.severity === 'critical')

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
          {activeProjects.map((project) => (
            <ProjectCard key={project.id} project={project} />
          ))}
        </div>
      </div>

      {/* Recent Files */}
      <div>
        <h2 className="text-xl font-semibold mb-4">Recent Files</h2>
        <RecentFilesList />
      </div>
    </div>
  )
}

function RecentFilesList() {
  const [files, setFiles] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  // FIX: track per-file loading state so the button gives feedback
  const [openingId, setOpeningId] = useState<string | null>(null)
  const [openError, setOpenError] = useState<string | null>(null)

  useEffect(() => {
    fetch('/api/files/recent?days=7&limit=5')
      .then((res) => res.json())
      .then((data) => {
        setFiles(data)
        setLoading(false)
      })
      .catch((e) => {
        console.error('Failed to load recent files', e)
        setLoading(false)
      })
  }, [])

  // FIX: openFolder must POST/GET to a backend endpoint that calls
  // the OS file manager. A pure frontend call cannot open Explorer/Nautilus.
  // The backend should run: `explorer /select,"<path>"` on Windows,
  // or `xdg-open "<dir>"` on Linux, or `open "<dir>"` on macOS.
  const handleOpenLocation = async (file: any) => {
    const fileId = file.id || file.filepath
    const filePath: string = file.filepath || file.full_path

    if (!filePath) {
      setOpenError('No file path available.')
      return
    }

    setOpeningId(fileId)
    setOpenError(null)

    try {
      // FIX: call the backend endpoint that opens the OS file manager.
      // Make sure your backend implements POST /api/files/open-location
      // and shells out to the OS. A frontend fetch alone cannot open Explorer.
      const res = await fetch('/api/files/open-location', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path: filePath }),
      })

      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(body?.error ?? `Server error ${res.status}`)
      }
    } catch (err: any) {
      console.error('Failed to open file location:', err)
      setOpenError(`Could not open location: ${err.message}`)
    } finally {
      setOpeningId(fileId)
      // Brief delay so the user sees the loading state
      setTimeout(() => setOpeningId(null), 800)
    }
  }

  if (loading) return <div className="text-gray-500">Loading recent files...</div>
  if (!files || files.length === 0)
    return (
      <div className="text-gray-500">
        No recent files found. Try scanning your drives in the File Browser.
      </div>
    )

  return (
    <div className="grid grid-cols-1 gap-3">
      {openError && (
        <div className="bg-red-500/10 text-red-400 p-3 rounded text-sm">
          {openError}
        </div>
      )}
      {files.map((file: any) => {
        const fileId = file.id || file.filepath
        const isOpening = openingId === fileId

        return (
          <div
            key={fileId}
            className="card p-4 flex justify-between items-center bg-gray-800/40"
          >
            <div className="flex flex-col overflow-hidden mr-4">
              <span className="font-medium text-blue-300 truncate">
                {file.filename || file.name}
              </span>
              <span className="text-xs text-gray-500 truncate mt-1">
                {file.parent_dir || file.path || file.full_path}
              </span>
            </div>
            {/* FIX: button calls handleOpenLocation which POSTs to the backend */}
            <button
              className="btn btn-secondary btn-sm flex-shrink-0"
              disabled={isOpening}
              onClick={() => handleOpenLocation(file)}
            >
              {isOpening ? 'Opening...' : 'Open Location'}
            </button>
          </div>
        )
      })}
    </div>
  )
}

function StatCard({
  icon: Icon,
  label,
  value,
  color,
}: {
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
