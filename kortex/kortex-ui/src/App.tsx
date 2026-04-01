import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Layout } from './components/Layout'
import { Dashboard } from './pages/Dashboard'
import { Projects } from './pages/Projects'
import { Problems } from './pages/Problems'
import { Workflows } from './pages/Workflows'
import { Decisions } from './pages/Decisions'
import { Tasks } from './pages/Tasks'
import { Audit } from './pages/Audit'
import { Settings } from './pages/Settings'
import PersonalityEditor from './components/PersonalityEditor'
import FileBrowser from './components/FileBrowser'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 1000 * 60, // 1 minute
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
})

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Layout />}>
            <Route index element={<Dashboard />} />
            <Route path="projects" element={<Projects />} />
            <Route path="problems" element={<Problems />} />
            <Route path="workflows" element={<Workflows />} />
            <Route path="decisions" element={<Decisions />} />
            <Route path="tasks" element={<Tasks />} />
            <Route path="audit" element={<Audit />} />
            <Route path="settings" element={<Settings />} />
            <Route path="personality" element={<PersonalityEditor />} />
            <Route path="files" element={<FileBrowser />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  )
}
