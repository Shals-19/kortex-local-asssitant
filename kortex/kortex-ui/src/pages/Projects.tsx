import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { Plus, FolderKanban, MoreVertical, Trash2, Edit2 } from 'lucide-react'
import type { Project, CreateProject } from '../types'

export function Projects() {
  const [showCreate, setShowCreate] = useState(false)
  const queryClient = useQueryClient()

  const { data: projects = [], isLoading } = useQuery<Project[]>({
    queryKey: ['projects'],
    queryFn: () => api.getProjects(),
  })

  const createMutation = useMutation({
    mutationFn: (data: CreateProject) => api.createProject(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      setShowCreate(false)
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.deleteProject(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
    },
  })

  // FIX: updateMutation wired up so the Edit modal can save changes.
  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: Partial<CreateProject> }) =>
      api.updateProject(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
    },
  })

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="page-title">Projects</h1>
        <button className="btn-primary" onClick={() => setShowCreate(true)}>
          <Plus size={16} className="inline mr-2" />
          New Project
        </button>
      </div>

      {isLoading ? (
        <div className="text-gray-400">Loading projects...</div>
      ) : projects.length === 0 ? (
        <div className="card text-center py-12">
          <FolderKanban size={48} className="mx-auto text-gray-600 mb-4" />
          <h3 className="text-lg font-medium text-gray-300 mb-2">No projects yet</h3>
          <p className="text-gray-500 mb-4">Create your first project to get started</p>
          <button className="btn-primary" onClick={() => setShowCreate(true)}>
            <Plus size={16} className="inline mr-2" />
            Create Project
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {projects.map((project) => (
            <ProjectCard
              key={project.id}
              project={project}
              onDelete={() => deleteMutation.mutate(project.id)}
              // FIX: pass onEdit so the card can open the edit modal
              onEdit={(data) => updateMutation.mutate({ id: project.id, data })}
            />
          ))}
        </div>
      )}

      {showCreate && (
        <CreateProjectModal
          onClose={() => setShowCreate(false)}
          onCreate={(data) => createMutation.mutate(data)}
          isLoading={createMutation.isPending}
        />
      )}
    </div>
  )
}

function ProjectCard({
  project,
  onDelete,
  onEdit,
}: {
  project: Project
  onDelete: () => void
  onEdit: (data: Partial<CreateProject>) => void
}) {
  const [showMenu, setShowMenu] = useState(false)
  // FIX: track whether the edit modal is open
  const [showEdit, setShowEdit] = useState(false)

  const statusColors: Record<string, string> = {
    active: 'badge-green',
    paused: 'badge-yellow',
    completed: 'badge-blue',
    archived: 'badge-gray',
  }

  const handleDelete = () => {
    setShowMenu(false) // close menu first
    onDelete()
  }

  const handleEditSave = (data: Partial<CreateProject>) => {
    onEdit(data)
    setShowEdit(false)
  }

  return (
    <>
      <div className="card-hover relative">
        <div className="flex items-start justify-between mb-3">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-lg bg-blue-500/20">
              <FolderKanban size={20} className="text-blue-400" />
            </div>
            <div>
              <h3 className="font-medium">{project.name}</h3>
              <span className={`${statusColors[project.status] ?? 'badge-gray'} text-xs`}>
                {project.status}
              </span>
            </div>
          </div>

          <div className="relative">
            <button
              className="p-1 hover:bg-gray-700 rounded"
              // FIX: toggle menu; stop propagation so clicks inside don't bubble
              onClick={(e) => {
                e.stopPropagation()
                setShowMenu((prev) => !prev)
              }}
            >
              <MoreVertical size={16} />
            </button>

            {showMenu && (
              <>
                {/* FIX: invisible overlay to close menu when clicking outside */}
                <div
                  className="fixed inset-0 z-0"
                  onClick={() => setShowMenu(false)}
                />
                <div className="absolute right-0 top-8 bg-gray-800 rounded-lg border border-gray-700 shadow-xl py-1 z-10">
                  <button
                    className="flex items-center gap-2 px-4 py-2 text-sm hover:bg-gray-700 w-full"
                    onClick={() => {
                      setShowMenu(false)
                      setShowEdit(true) // FIX: actually open the edit modal
                    }}
                  >
                    <Edit2 size={14} />
                    Edit
                  </button>
                  <button
                    className="flex items-center gap-2 px-4 py-2 text-sm text-red-400 hover:bg-gray-700 w-full"
                    onClick={handleDelete}
                  >
                    <Trash2 size={14} />
                    Delete
                  </button>
                </div>
              </>
            )}
          </div>
        </div>

        <p className="text-sm text-gray-400 mb-4 line-clamp-2">
          {project.description || 'No description'}
        </p>

        <div className="flex items-center justify-between text-xs text-gray-500">
          <span>Personality: {project.personality}</span>
          <span>{new Date(project.created_at).toLocaleDateString()}</span>
        </div>
      </div>

      {/* FIX: Edit modal rendered outside the card div to avoid stacking context issues */}
      {showEdit && (
        <EditProjectModal
          project={project}
          onClose={() => setShowEdit(false)}
          onSave={handleEditSave}
        />
      )}
    </>
  )
}

// FIX: New EditProjectModal pre-populated with existing project data
function EditProjectModal({
  project,
  onClose,
  onSave,
}: {
  project: Project
  onClose: () => void
  onSave: (data: Partial<CreateProject>) => void
}) {
  const [name, setName] = useState(project.name)
  const [description, setDescription] = useState(project.description ?? '')
  const [path, setPath] = useState(project.path ?? '')

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!name.trim()) return
    onSave({
      name: name.trim(),
      description: description.trim() || undefined,
      path: path.trim() || undefined,
    })
  }

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
      <div className="card w-full max-w-md mx-4">
        <h2 className="text-lg font-semibold mb-4">Edit Project</h2>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="label">Project Name</label>
            <input
              type="text"
              className="input"
              value={name}
              onChange={(e) => setName(e.target.value)}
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
            />
          </div>
          <div>
            <label className="label">Path</label>
            <input
              type="text"
              className="input"
              value={path}
              onChange={(e) => setPath(e.target.value)}
            />
          </div>
          <div className="flex justify-end gap-3">
            <button type="button" className="btn-ghost" onClick={onClose}>
              Cancel
            </button>
            <button
              type="submit"
              className="btn-primary"
              disabled={!name.trim()}
            >
              Save Changes
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

function CreateProjectModal({
  onClose,
  onCreate,
  isLoading,
}: {
  onClose: () => void
  onCreate: (data: CreateProject) => void
  isLoading: boolean
}) {
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [path, setPath] = useState('')

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (name.trim() && path.trim()) {
      onCreate({
        name: name.trim(),
        description: description.trim() || undefined,
        path: path.trim(),
      })
    }
  }

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
      <div className="card w-full max-w-md mx-4">
        <h2 className="text-lg font-semibold mb-4">Create New Project</h2>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="label">Project Name</label>
            <input
              type="text"
              className="input"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="my-awesome-project"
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
              placeholder="What is this project about?"
            />
          </div>
          <div>
            <label className="label">Path</label>
            <input
              type="text"
              className="input"
              value={path}
              onChange={(e) => setPath(e.target.value)}
              placeholder="/host_c/Users/Kaligrapher/Documents/Projects/my-project"
            />
          </div>
          <div className="flex justify-end gap-3">
            <button type="button" className="btn-ghost" onClick={onClose}>
              Cancel
            </button>
            <button
              type="submit"
              className="btn-primary"
              disabled={!name.trim() || !path.trim() || isLoading}
            >
              {isLoading ? 'Creating...' : 'Create Project'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
