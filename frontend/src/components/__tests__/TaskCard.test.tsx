/**
 * TaskCard Component Tests
 * Tests rendering of task information including title, priority badge, and story points
 */

import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { TaskCard } from '../TaskCard';
import { Task } from '@/types/index';

describe('TaskCard Component', () => {
  const mockTask: Task = {
    id: 'task-1',
    title: 'Implement user authentication',
    description: 'Add login and signup functionality',
    status: 'in_progress',
    priority: 'high',
    storyPoints: 8,
    sprintId: 'sprint-1',
    tags: ['backend', 'security'],
    createdAt: '2026-01-01T10:00:00Z',
    updatedAt: '2026-03-03T10:00:00Z',
    progress: 0,
    subtaskTotal: 0,
    subtaskDone: 0,
  };

  it('should render the task title', () => {
    render(<TaskCard task={mockTask} />);
    expect(screen.getByText('Implement user authentication')).toBeInTheDocument();
  });

  it('should render the priority badge', () => {
    render(<TaskCard task={mockTask} />);
    const badge = screen.getByText('high');
    expect(badge).toBeInTheDocument();
    expect(badge).toHaveClass('priority-badge');
  });

  it('should render story points when available', () => {
    render(<TaskCard task={mockTask} />);
    expect(screen.getByText('8 pts')).toBeInTheDocument();
  });

  it('should render correctly with low priority', () => {
    const lowPriorityTask: Task = {
      ...mockTask,
      priority: 'low',
    };
    render(<TaskCard task={lowPriorityTask} />);
    expect(screen.getByText('low')).toBeInTheDocument();
  });

  it('should render correctly with critical priority', () => {
    const criticalTask: Task = {
      ...mockTask,
      priority: 'critical',
    };
    render(<TaskCard task={criticalTask} />);
    expect(screen.getByText('critical')).toBeInTheDocument();
  });

  it('should not render story points if storyPoints is undefined', () => {
    const taskWithoutPoints: Task = {
      ...mockTask,
      storyPoints: 0,
    };
    render(<TaskCard task={taskWithoutPoints} />);
    expect(screen.queryByText(/pts$/)).not.toBeInTheDocument();
  });
});
