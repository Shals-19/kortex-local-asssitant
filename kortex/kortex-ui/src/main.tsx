import React from 'react'
import ReactDOM from 'react-dom/client'
import { App } from './App'
import { wsClient } from './api/websocket'
import './index.css'

// Initialize WebSocket connection
wsClient.connect()

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
