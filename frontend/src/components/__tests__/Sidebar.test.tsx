import { fireEvent, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { MemoryRouter } from 'react-router-dom'
import { Sidebar } from '../Sidebar'
import type { Task } from '@/types'

interface MockAuthUser {
  displayName: string
  role: 'admin' | 'developer' | 'viewer'
}

interface MockAuthState {
  user: MockAuthUser | null
  logout: () => void
}

interface MockTaskState {
  tasks: Task[]
}

const mockLogout = vi.fn()

let mockAuthState: MockAuthState = {
  user: {
    displayName: 'Ada Lovelace',
    role: 'developer',
  },
  logout: mockLogout,
}

let mockTaskState: MockTaskState = {
  tasks: [],
}

vi.mock('@/stores/authStore', () => ({
  useAuthStore: () => mockAuthState,
}))

vi.mock('@/stores/taskStore', () => ({
  useTaskStore: (selector: (state: MockTaskState) => unknown) => selector(mockTaskState),
}))

function makeTask(id: string, status: Task['status']): Task {
  return {
    id,
    title: `Task ${id}`,
    description: 'Task description',
    status,
    priority: 'medium',
    storyPoints: 3,
    sprintId: 'sprint-1',
    tags: [],
    createdAt: '2026-01-01T10:00:00Z',
    updatedAt: '2026-01-01T10:00:00Z',
    progress: 0,
    subtaskTotal: 0,
    subtaskDone: 0,
  }
}

function renderSidebar() {
  render(
    <MemoryRouter>
      <Sidebar />
    </MemoryRouter>,
  )
}

describe('Sidebar', () => {
  beforeEach(() => {
    mockLogout.mockClear()
    mockAuthState = {
      user: {
        displayName: 'Ada Lovelace',
        role: 'developer',
      },
      logout: mockLogout,
    }
    mockTaskState = {
      tasks: [],
    }
  })

  it('shows users navigation item for admin role', () => {
    mockAuthState = {
      ...mockAuthState,
      user: {
        displayName: 'Root User',
        role: 'admin',
      },
    }

    renderSidebar()

    expect(screen.getByText('Users')).toBeInTheDocument()
  })

  it('hides users navigation item for non-admin role', () => {
    renderSidebar()

    expect(screen.queryByText('Users')).not.toBeInTheDocument()
  })

  it('shows active task count badge', () => {
    mockTaskState = {
      tasks: [
        makeTask('1', 'todo'),
        makeTask('2', 'in_progress'),
        makeTask('3', 'done'),
      ],
    }

    renderSidebar()

    expect(screen.getByText('2')).toBeInTheDocument()
  })

  it('calls logout when sign out is clicked', () => {
    renderSidebar()

    fireEvent.click(screen.getByLabelText('Sign out'))

    expect(mockLogout).toHaveBeenCalledTimes(1)
  })
})
