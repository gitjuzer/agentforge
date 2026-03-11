import React, { useEffect } from 'react'
import { Routes, Route } from 'react-router-dom'
import { Sidebar } from '@/components/Sidebar'
import { Dashboard } from '@/pages/Dashboard'
import { TaskBoard } from '@/pages/TaskBoard'
import { Chat } from '@/pages/Chat'
import { Metrics } from '@/pages/Metrics'
import { Settings } from '@/pages/Settings'
import { SprintsPage } from '@/pages/Sprints'
import { Brainstorm } from '@/pages/Brainstorm'
import { Memory } from '@/pages/Memory'
import { Users } from '@/pages/Users'
import { Login } from '@/pages/Login'
import { Register } from '@/pages/Register'
import { AuthGuard } from '@/components/AuthGuard'
import { useAuthStore } from '@/stores/authStore'
import { useRealtimeSync } from '@/hooks/useRealtimeSync'
import { AgentStatusBar } from '@/components/AgentStatusBar'

class ErrorBoundary extends React.Component<
  { children: React.ReactNode },
  { error: Error | null }
> {
  state = { error: null as Error | null }

  static getDerivedStateFromError(error: Error) {
    return { error }
  }

  render() {
    if (this.state.error) {
      return (
        <div className="p-8 text-red-400">
          <h1 className="text-xl font-bold mb-2">Something went wrong</h1>
          <pre className="text-sm bg-slate-800 p-4 rounded overflow-auto whitespace-pre-wrap">
            {this.state.error.message}
            {'\n\n'}
            {this.state.error.stack}
          </pre>
          <button
            className="mt-4 px-4 py-2 bg-slate-700 rounded text-slate-200 hover:bg-slate-600"
            onClick={() => this.setState({ error: null })}
          >
            Try again
          </button>
        </div>
      )
    }
    return this.props.children
  }
}

function App() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated)
  const checkAuth = useAuthStore((s) => s.checkAuth)
  const isLoading = useAuthStore((s) => s.isLoading)
  useRealtimeSync()

  useEffect(() => {
    checkAuth()
  }, [checkAuth])

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-screen bg-slate-900">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500" />
      </div>
    )
  }

  return (
    <div className="flex min-h-screen bg-slate-900 text-slate-100">
      {isAuthenticated && <Sidebar />}

      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        {isAuthenticated && <AgentStatusBar />}
        <main className="flex-1 overflow-y-auto">
          <ErrorBoundary>
            <Routes>
              <Route path="/login"    element={<Login />} />
              <Route path="/register" element={<Register />} />
              <Route path="/"         element={<AuthGuard><Dashboard /></AuthGuard>} />
              <Route path="/tasks"    element={<AuthGuard><TaskBoard /></AuthGuard>} />
              <Route path="/sprints"  element={<AuthGuard><SprintsPage /></AuthGuard>} />
              <Route path="/brainstorm" element={<AuthGuard><Brainstorm /></AuthGuard>} />
              <Route path="/chat"     element={<AuthGuard><Chat /></AuthGuard>} />
              <Route path="/metrics"  element={<AuthGuard><Metrics /></AuthGuard>} />
              <Route path="/memory"   element={<AuthGuard><Memory /></AuthGuard>} />
              <Route path="/users"    element={<AuthGuard><Users /></AuthGuard>} />
              <Route path="/settings" element={<AuthGuard><Settings /></AuthGuard>} />
            </Routes>
          </ErrorBoundary>
        </main>
      </div>
    </div>
  )
}

export default App
