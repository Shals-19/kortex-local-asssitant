import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { Sliders, Palette, Shield } from 'lucide-react'
import { useState } from 'react'
import type { Personality } from '../types'

export function Settings() {
  const [activeTab, setActiveTab] = useState<'general' | 'personalities' | 'appearance'>('general')

  const tabs = [
    { id: 'general', label: 'General', icon: Sliders },
    { id: 'personalities', label: 'AI Personalities', icon: Shield },
    { id: 'appearance', label: 'Appearance', icon: Palette },
  ] as const

  return (
    <div className="space-y-6">
      <h1 className="page-title">Settings</h1>

      <div className="flex gap-6">
        {/* Sidebar */}
        <div className="w-48 space-y-1">
          {tabs.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              onClick={() => setActiveTab(id)}
              className={`w-full flex items-center gap-2 px-3 py-2 rounded-lg text-sm transition-colors ${
                activeTab === id
                  ? 'bg-blue-600/20 text-blue-400'
                  : 'text-gray-400 hover:text-white hover:bg-gray-800'
              }`}
            >
              <Icon size={16} />
              {label}
            </button>
          ))}
        </div>

        {/* Content */}
        <div className="flex-1">
          {activeTab === 'general' && <GeneralSettings />}
          {activeTab === 'personalities' && <PersonalitiesSettings />}
          {activeTab === 'appearance' && <AppearanceSettings />}
        </div>
      </div>
    </div>
  )
}

function GeneralSettings() {
  return (
    <div className="card space-y-6">
      <h2 className="section-title">General Settings</h2>

      <div className="space-y-4">
        <div>
          <label className="label">Data Directory</label>
          <div className="flex gap-2">
            <input
              type="text"
              className="input flex-1"
              value="~/.kortex"
              readOnly
            />
            <button className="btn-secondary">Change</button>
          </div>
          <p className="text-xs text-gray-500 mt-1">
            Where KORTEX stores all project data
          </p>
        </div>

        <div>
          <label className="label">API Endpoint</label>
          <input
            type="text"
            className="input"
            value="http://localhost:8420"
            readOnly
          />
        </div>

        <div className="flex items-center justify-between">
          <div>
            <div className="font-medium text-sm">Auto-refresh</div>
            <div className="text-xs text-gray-500">Automatically refresh data</div>
          </div>
          <label className="relative inline-flex cursor-pointer">
            <input type="checkbox" className="sr-only peer" defaultChecked />
            <div className="w-11 h-6 bg-gray-700 peer-focus:ring-2 peer-focus:ring-blue-500 rounded-full peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-blue-600"></div>
          </label>
        </div>

        <div className="flex items-center justify-between">
          <div>
            <div className="font-medium text-sm">Notifications</div>
            <div className="text-xs text-gray-500">Desktop notifications for events</div>
          </div>
          <label className="relative inline-flex cursor-pointer">
            <input type="checkbox" className="sr-only peer" />
            <div className="w-11 h-6 bg-gray-700 peer-focus:ring-2 peer-focus:ring-blue-500 rounded-full peer peer-checked:after:translate-x-full after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-blue-600"></div>
          </label>
        </div>
      </div>
    </div>
  )
}

function PersonalitiesSettings() {
  const { data: personalities = [], isLoading } = useQuery<Personality[]>({
    queryKey: ['personalities'],
    queryFn: () => api.getPersonalities(),
  })

  return (
    <div className="card space-y-6">
      <h2 className="section-title">AI Personalities</h2>
      <p className="text-sm text-gray-400">
        Configure how KORTEX's AI behaves for different projects
      </p>

      {isLoading ? (
        <div className="text-gray-400">Loading personalities...</div>
      ) : personalities.length === 0 ? (
        <div className="text-gray-500">No personalities configured</div>
      ) : (
        <div className="space-y-4">
          {personalities.map((personality) => (
            <div key={personality.id} className="p-4 bg-gray-800 rounded-lg">
              <div className="flex items-center justify-between mb-3">
                <h3 className="font-medium">{personality.name}</h3>
                <button className="btn-ghost btn-sm">Edit</button>
              </div>
              <p className="text-sm text-gray-400 mb-4">{personality.description}</p>

              <div className="grid grid-cols-2 gap-4">
                <TraitSlider
                  label="Autonomy"
                  value={personality.traits.autonomy}
                />
                <TraitSlider
                  label="Risk Tolerance"
                  value={personality.traits.risk_tolerance}
                />
                <TraitSlider
                  label="Verbosity"
                  value={personality.traits.verbosity}
                />
                <TraitSlider
                  label="Proactivity"
                  value={personality.traits.proactivity}
                />
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

function TraitSlider({ label, value }: { label: string; value: number }) {
  return (
    <div>
      <div className="flex justify-between text-xs mb-1">
        <span className="text-gray-400">{label}</span>
        <span className="text-gray-500">{Math.round(value * 100)}%</span>
      </div>
      <div className="h-2 bg-gray-700 rounded-full overflow-hidden">
        <div
          className="h-full bg-blue-500 rounded-full"
          style={{ width: `${value * 100}%` }}
        />
      </div>
    </div>
  )
}

function AppearanceSettings() {
  return (
    <div className="card space-y-6">
      <h2 className="section-title">Appearance</h2>

      <div className="space-y-4">
        <div>
          <label className="label">Theme</label>
          <select className="input w-48">
            <option value="dark">Dark</option>
            <option value="light" disabled>Light (coming soon)</option>
          </select>
        </div>

        <div>
          <label className="label">Accent Color</label>
          <div className="flex gap-2">
            {['blue', 'purple', 'green', 'red', 'orange'].map((color) => (
              <button
                key={color}
                className={`w-8 h-8 rounded-full bg-${color}-500 ring-2 ring-offset-2 ring-offset-gray-900 ${
                  color === 'blue' ? 'ring-white' : 'ring-transparent'
                }`}
              />
            ))}
          </div>
        </div>

        <div>
          <label className="label">Font Size</label>
          <select className="input w-48">
            <option value="sm">Small</option>
            <option value="md">Medium</option>
            <option value="lg">Large</option>
          </select>
        </div>
      </div>
    </div>
  )
}
