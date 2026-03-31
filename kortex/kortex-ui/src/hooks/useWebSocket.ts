import { useEffect, useCallback } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { wsClient } from '../api/websocket'

export function useWebSocketEvent(event: string, callback: (data: unknown) => void) {
  useEffect(() => {
    return wsClient.on(event, callback)
  }, [event, callback])
}

export function useWebSocketInvalidation() {
  const queryClient = useQueryClient()

  const handleEvent = useCallback(
    (event: string) => {
      // Invalidate relevant queries based on event type
      if (event.startsWith('project.')) {
        queryClient.invalidateQueries({ queryKey: ['projects'] })
      }
      if (event.startsWith('problem.')) {
        queryClient.invalidateQueries({ queryKey: ['problems'] })
      }
      if (event.startsWith('workflow.')) {
        queryClient.invalidateQueries({ queryKey: ['workflows'] })
      }
      if (event.startsWith('decision.')) {
        queryClient.invalidateQueries({ queryKey: ['decisions'] })
      }
      if (event.startsWith('task.')) {
        queryClient.invalidateQueries({ queryKey: ['tasks'] })
      }
      if (event.startsWith('undo.')) {
        queryClient.invalidateQueries({ queryKey: ['undo-stack'] })
      }
    },
    [queryClient]
  )

  useEffect(() => {
    const events = [
      'project.updated',
      'problem.created',
      'problem.resolved',
      'workflow.started',
      'workflow.completed',
      'decision.pending',
      'decision.decided',
      'task.created',
      'task.updated',
      'undo.available',
    ]

    const unsubscribers = events.map((event) =>
      wsClient.on(event, () => handleEvent(event))
    )

    return () => {
      unsubscribers.forEach((unsub) => unsub())
    }
  }, [handleEvent])
}
