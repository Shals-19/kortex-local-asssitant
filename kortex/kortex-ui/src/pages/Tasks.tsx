import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import {
  ListTodo,
  Plus,
  Circle,
  Clock,
  Loader2,
  CheckCircle,
  AlertTriangle,
} from 'lucide-react'
import type { Task, CreateTask, Project } from '../types'

export function Tasks() {
  const [projectId, setProjectId] = useState<string>('')
  const [showCreate, setShowCreate] = useState(false)
  const queryClient = useQueryClient()

  const { data: projects = [] } = useQuery<Project[]>({
    queryKey: ['projects'],
    queryFn: () => api.getProjects(),
  })

  const { data: tasks = [], isLoading } = useQuery<Task[]>({
    queryKey: ['tasks', projectId],
    queryFn: () => api.getTasks(projectId),
    enabled: !!projectId,
  })

  const createMutation = useMutation({
    mutationFn: (data: CreateTask) => api.createTask(projectId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['tasks', projectId] })
      setShowCreate(false)
    },
  })

  // Group tasks by status
  const columns: { status: Task['status']; label: string; icon: typeof Circle }[] = [
    { status: 'todo', label: 'To Do', icon: Circle },
    { status: 'in_progress', label: 'In Progress', icon: Loader2 },
    { status: 'blocked', label: 'Blocked', icon: AlertTriangle },
    { status: 'review', label: 'Review', icon: Clock },
    { status: 'done', label: 'Done', icon: CheckCircle },
  ]

  const tasksByStatus = columns.reduce((acc, col) => {
    acc[col.status] = tasks.filter((t) => t.status === col.status)
    return acc
  }, {} as Record<Task['status'], Task[]>)

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="page-title">Tasks</h1>
        <div className="flex items-center gap-3">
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
          {projectId && (
            <button className="btn-primary" onClick={() => setShowCreate(true)}>
              <Plus size={16} className="inline mr-2" />
              Add Task
            </button>
          )}
        </div>
      </div>

      {!projectId ? (
        <div className="card text-center py-12">
          <ListTodo size={48} className="mx-auto text-gray-600 mb-4" />
          <h3 className="text-lg font-medium text-gray-300 mb-2">Select a project</h3>
          <p className="text-gray-500">Choose a project to view its tasks</p>
        </div>
      ) : isLoading ? (
        <div className="text-gray-400">Loading tasks...</div>
      ) : (
        <div className="flex gap-4 overflow-x-auto pb-4">
          {columns.map(({ status, label, icon: Icon }) => (
            <div key={status} className="flex-shrink-0 w-72">
              <div className="flex items-center gap-2 mb-3 px-2">
                <Icon
                  size={16}
                  className={
                    status === 'done'
                      ? 'text-green-400'
                      : status === 'blocked'
                      ? 'text-red-400'
                      : status === 'in_progress'
                      ? 'text-blue-400'
                      : 'text-gray-400'
                  }
                />
                <span className="font-medium text-sm">{label}</span>
                <span className="text-xs text-gray-500">
                  {tasksByStatus[status]?.length || 0}
                </span>
              </div>
              <div className="space-y-2">
                {tasksByStatus[status]?.map((task) => (
                  <TaskCard
                    key={task.id}
                    task={task}
                  />
                ))}
                {tasksByStatus[status]?.length === 0 && (
                  <div className="text-center py-8 text-gray-600 text-sm border-2 border-dashed border-gray-800 rounded-lg">
                    No tasks
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {showCreate && (
        <CreateTaskModal
          onClose={() => setShowCreate(false)}
          onCreate={(data) => createMutation.mutate(data)}
          isLoading={createMutation.isPending}
        />
      )}
    </div>
  )
}

function TaskCard({
  task,
}: {
  task: Task
}){
  const priorityColors = {
    urgent: 'border-red-500',
    high: 'border-orange-500',
    medium: 'border-blue-500',
    low: 'border-gray-500',
  }

  return (
    <div
      className={`card-hover cursor-pointer border-l-2 ${priorityColors[task.priority]}`}
    >
      <div className="flex items-start justify-between gap-2">
        <h4 className="font-medium text-sm">{task.title}</h4>
        {task.assignee && (
          <span className={`badge-${task.assignee === 'ai' ? 'purple' : 'blue'} text-[10px]`}>
            {task.assignee}
          </span>
        )}
      </div>
      {task.description && (
        <p className="text-xs text-gray-400 mt-1 line-clamp-2">{task.description}</p>
      )}
      <div className="flex items-center justify-between mt-2">
        <span className="text-[10px] text-gray-500">{task.priority}</span>
        {task.due_date && (
          <span className="text-[10px] text-gray-500">
            Due: {new Date(task.due_date).toLocaleDateString()}
          </span>
        )}
      </div>
    </div>
  )
}

function CreateTaskModal({
  onClose,
  onCreate,
  isLoading,
}: {
  onClose: () => void
  onCreate: (data: CreateTask) => void
  isLoading: boolean
}) {
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [priority, setPriority] = useState<Task['priority']>('medium')

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (title.trim()) {
      onCreate({
        title: title.trim(),
        description: description.trim() || undefined,
        priority,
      })
    }
  }

  return (
    <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50">
      <div className="card w-full max-w-md mx-4">
        <h2 className="text-lg font-semibold mb-4">Create New Task</h2>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="label">Task Title</label>
            <input
              type="text"
              className="input"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="What needs to be done?"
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
              placeholder="Add more details..."
            />
          </div>
          <div>
            <label className="label">Priority</label>
            <select
              className="input"
              value={priority}
              onChange={(e) => setPriority(e.target.value as Task['priority'])}
            >
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
              <option value="urgent">Urgent</option>
            </select>
          </div>
          <div className="flex justify-end gap-3">
            <button type="button" className="btn-ghost" onClick={onClose}>
              Cancel
            </button>
            <button
              type="submit"
              className="btn-primary"
              disabled={!title.trim() || isLoading}
            >
              {isLoading ? 'Creating...' : 'Create Task'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
