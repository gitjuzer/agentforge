import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { Login } from '../Login'

interface MockAuthStore {
  login: (email: string, password: string) => Promise<void>
  error: string | null
  isLoading: boolean
  clearError: () => void
}

let mockAuthStore: MockAuthStore = {
  login: vi.fn(async () => {}),
  error: null,
  isLoading: false,
  clearError: vi.fn(),
}

vi.mock('@/stores/authStore', () => ({
  useAuthStore: () => mockAuthStore,
}))

function renderLogin(initialPath: string, state?: { from?: { pathname?: string } }) {
  render(
    <MemoryRouter initialEntries={[{ pathname: initialPath, state }]}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/" element={<div>Dashboard Home</div>} />
        <Route path="/tasks" element={<div>Tasks Page</div>} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('Login page', () => {
  beforeEach(() => {
    mockAuthStore = {
      login: vi.fn(async () => {}),
      error: null,
      isLoading: false,
      clearError: vi.fn(),
    }
  })

  it('clears previous auth errors on mount', () => {
    renderLogin('/login')
    expect(mockAuthStore.clearError).toHaveBeenCalledTimes(1)
  })

  it('renders auth error from store', () => {
    mockAuthStore = {
      ...mockAuthStore,
      error: 'Invalid credentials',
    }

    renderLogin('/login')

    expect(screen.getByText('Invalid credentials')).toBeInTheDocument()
  })

  it('submits email/password to login action', async () => {
    renderLogin('/login')

    fireEvent.change(screen.getByLabelText('Email'), {
      target: { value: 'dev@agentforge.ai' },
    })
    fireEvent.change(screen.getByLabelText('Password'), {
      target: { value: 'safe-password' },
    })

    fireEvent.click(screen.getByRole('button', { name: 'Sign In' }))

    await waitFor(() => {
      expect(mockAuthStore.login).toHaveBeenCalledWith('dev@agentforge.ai', 'safe-password')
    })
  })

  it('navigates to previous route after successful login', async () => {
    renderLogin('/login', { from: { pathname: '/tasks' } })

    fireEvent.change(screen.getByLabelText('Email'), {
      target: { value: 'dev@agentforge.ai' },
    })
    fireEvent.change(screen.getByLabelText('Password'), {
      target: { value: 'safe-password' },
    })

    fireEvent.click(screen.getByRole('button', { name: 'Sign In' }))

    await waitFor(() => {
      expect(screen.getByText('Tasks Page')).toBeInTheDocument()
    })
  })
})
