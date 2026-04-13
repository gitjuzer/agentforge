import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { AuthGuard } from '../AuthGuard'

interface MockAuthState {
  isAuthenticated: boolean
  isLoading: boolean
}

let mockAuthState: MockAuthState = {
  isAuthenticated: false,
  isLoading: false,
}

vi.mock('@/stores/authStore', () => ({
  useAuthStore: (selector: (state: MockAuthState) => unknown) => selector(mockAuthState),
}))

function renderProtectedRoute() {
  render(
    <MemoryRouter initialEntries={['/tasks']}>
      <Routes>
        <Route path="/login" element={<div>Login Screen</div>} />
        <Route
          path="/tasks"
          element={
            <AuthGuard>
              <div>Protected Content</div>
            </AuthGuard>
          }
        />
      </Routes>
    </MemoryRouter>,
  )
}

describe('AuthGuard', () => {
  it('shows loading state while auth is loading', () => {
    mockAuthState = {
      isAuthenticated: false,
      isLoading: true,
    }

    renderProtectedRoute()

    expect(screen.getByText('Loading...')).toBeInTheDocument()
  })

  it('redirects to login when unauthenticated', () => {
    mockAuthState = {
      isAuthenticated: false,
      isLoading: false,
    }

    renderProtectedRoute()

    expect(screen.getByText('Login Screen')).toBeInTheDocument()
  })

  it('renders children when authenticated', () => {
    mockAuthState = {
      isAuthenticated: true,
      isLoading: false,
    }

    renderProtectedRoute()

    expect(screen.getByText('Protected Content')).toBeInTheDocument()
  })
})
