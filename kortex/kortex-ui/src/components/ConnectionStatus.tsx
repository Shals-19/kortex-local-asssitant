import { useEffect, useState } from 'react'
import { Wifi, WifiOff } from 'lucide-react'
import { wsClient } from '../api/websocket'

export function ConnectionStatus() {
  const [connected, setConnected] = useState(false)

  useEffect(() => {
    const unsubConnect = wsClient.on('connected', () => setConnected(true))
    const unsubDisconnect = wsClient.on('disconnected', () => setConnected(false))

    // Check initial state
    setConnected(wsClient.isConnected)

    return () => {
      unsubConnect()
      unsubDisconnect()
    }
  }, [])

  return (
    <div className="flex items-center gap-2 text-xs">
      {connected ? (
        <>
          <Wifi size={14} className="text-green-500" />
          <span className="text-gray-400">Connected</span>
        </>
      ) : (
        <>
          <WifiOff size={14} className="text-red-500" />
          <span className="text-gray-400">Disconnected</span>
        </>
      )}
    </div>
  )
}
