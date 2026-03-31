import { Undo2 } from 'lucide-react'
import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import type { UndoEntry } from '../types'

export function UndoStack() {
  const [expanded, setExpanded] = useState(false)
  const queryClient = useQueryClient()

  const { data: stack = [] } = useQuery<UndoEntry[]>({
    queryKey: ['undo-stack'],
    queryFn: () => api.getUndoStack(),
    refetchInterval: 5000,
  })

  const undoMutation = useMutation({
    mutationFn: (id: string) => api.undo(id),
    onSuccess: () => {
      queryClient.invalidateQueries()
    },
  })

  const undoLast = () => {
    if (stack.length > 0) {
      undoMutation.mutate(stack[0].id)
    }
  }

  return (
    <div className="relative">
      <button
        onClick={undoLast}
        disabled={!stack.length || undoMutation.isPending}
        onContextMenu={(e) => {
          e.preventDefault()
          setExpanded(!expanded)
        }}
        className="flex items-center gap-2 w-full px-3 py-2 rounded-lg bg-gray-800 hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
      >
        <Undo2 size={16} className={undoMutation.isPending ? 'animate-spin' : ''} />
        <span className="flex-1 text-left text-sm">Undo</span>
        {stack.length > 0 && (
          <span className="text-xs bg-blue-600 px-2 py-0.5 rounded-full">
            {stack.length}
          </span>
        )}
      </button>

      {expanded && stack.length > 0 && (
        <div className="absolute bottom-full left-0 w-full mb-2 bg-gray-800 rounded-lg border border-gray-700 shadow-xl overflow-hidden">
          <div className="max-h-48 overflow-auto">
            {stack.slice(0, 5).map((entry) => (
              <button
                key={entry.id}
                className="w-full text-left text-xs p-2 hover:bg-gray-700 cursor-pointer transition-colors"
                onClick={() => {
                  undoMutation.mutate(entry.id)
                  setExpanded(false)
                }}
              >
                <div className="text-gray-300 truncate">{entry.description}</div>
                <div className="text-gray-500 text-[10px]">
                  {new Date(entry.timestamp).toLocaleTimeString()}
                </div>
              </button>
            ))}
          </div>
          <div className="p-2 border-t border-gray-700">
            <button
              onClick={() => setExpanded(false)}
              className="text-xs text-gray-400 hover:text-white"
            >
              Close
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
