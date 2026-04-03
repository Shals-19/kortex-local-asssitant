import { Outlet, NavLink } from 'react-router-dom'
import {
  LayoutDashboard,
  FolderKanban,
  AlertCircle,
  Workflow,
  FileCheck,
  ListTodo,
  ScrollText,
  Settings,
  Brain,
  Files,
} from 'lucide-react'
import { UndoStack } from './UndoStack'
import { ConnectionStatus } from './ConnectionStatus'
import { VoiceAssistant } from './VoiceAssistant'

const navItems = [
  { to: '/', icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/projects', icon: FolderKanban, label: 'Projects' },
  { to: '/problems', icon: AlertCircle, label: 'Problems' },
  { to: '/workflows', icon: Workflow, label: 'Workflows' },
  { to: '/decisions', icon: FileCheck, label: 'Decisions' },
  { to: '/tasks', icon: ListTodo, label: 'Tasks' },
  { to: '/files', icon: Files, label: 'File Browser' },
  { to: '/personality', icon: Brain, label: 'Personality' },
  { to: '/audit', icon: ScrollText, label: 'Audit Log' },
  { to: '/settings', icon: Settings, label: 'Settings' },
]

export function Layout() {
  return (
    <div className="flex h-screen bg-gray-950 text-gray-100">
      {/* Sidebar */}
      <aside className="w-64 bg-gray-900 border-r border-gray-800 flex flex-col">
        <div className="p-4">
          <h1 className="text-2xl font-bold text-blue-400">KORTEX</h1>
          <p className="text-xs text-gray-500">Local Intelligence</p>
        </div>

        <nav className="mt-4 flex-1">
          {navItems.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-3 px-4 py-2 text-sm transition-colors ${
                  isActive
                    ? 'bg-blue-600/20 text-blue-400 border-r-2 border-blue-400'
                    : 'text-gray-400 hover:text-white hover:bg-gray-800'
                }`
              }
            >
              <Icon size={18} />
              {label}
            </NavLink>
          ))}
        </nav>

        {/* Status and Undo Stack in Sidebar */}
        <div className="p-4 border-t border-gray-800 space-y-3">
          <VoiceAssistant />
          <ConnectionStatus />
          <UndoStack />
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 overflow-auto">
        <div className="p-6 max-w-7xl mx-auto">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
