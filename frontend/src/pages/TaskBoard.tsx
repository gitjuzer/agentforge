import { useState, useEffect, useRef } from 'react'
import { Plus, Filter, Search, X, ChevronDown } from 'lucide-react'
import { TaskCard } from '@/components/TaskCard'
import { useTaskStore } from '@/stores/taskStore'
import { useSprintStore } from '@/stores/sprintStore'
import type { Task, TaskStatus, TaskPriority, ModelName } from '@/types'

// ─── Column config ─────────────────────────────────────────────────────────────

interface Column {
  status: TaskStatus
  label: string
  color: string
  headerClass: string
}

const COLUMNS: Column[] = [
  { status: 'backlog',     label: 'Backlog',     color: 'bg-slate-500',   headerClass: 'border-slate-500/50' },
  { status: 'todo',        label: 'Todo',        color: 'bg-blue-500',    headerClass: 'border-blue-500/50'  },
  { status: 'in_progress', label: 'In Progress', color: 'bg-yellow-500',  headerClass: 'border-yellow-500/50'},
  { status: 'review',      label: 'Review',      color: 'bg-purple-500',  headerClass: 'border-purple-500/50'},
  { status: 'done',        label: 'Done',        color: 'bg-emerald-500', headerClass: 'border-emerald-500/50'},
]

// ─── Add Task Modal (lightweight) ─────────────────────────────────────────────

function AddTaskModal({
  defaultStatus,
  onClose,
}: {
  defaultStatus: TaskStatus
  onClose: () => void
}) {
  const createTask = useTaskStore((s) => s.createTask)
  const sprints = useSprintStore((s) => s.sprints)
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [priority, setPriority] = useState<TaskPriority>('medium')
  const [model, setModel] = useState<ModelName>('auto')
  const [points, setPoints] = useState(2)
  const [sprintId, setSprintId] = useState<string>('')

  const handleSave = async () => {
    if (!title.trim()) return
    await createTask({
      title: title.trim(),
      description: description.trim() || undefined,
      status: defaultStatus,
      priority,
      storyPoints: points,
      assignee: model,
      sprintId: sprintId || undefined,
    })
    onClose()
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm animate-fade-in">
      <div className="bg-slate-800 border border-slate-700 rounded-2xl p-6 w-full max-w-md shadow-2xl">
        <div className="flex items-center justify-between mb-5">
          <h2 className="text-base font-semibold text-slate-100">New Task</h2>
          <button onClick={onClose} className="btn-ghost p-1.5"><X size={16} /></button>
        </div>

        <div className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1.5">Title</label>
            <input
              autoFocus
              className="input-field"
              placeholder="Task title..."
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSave()}
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1.5">Description <span className="text-slate-600">(optional)</span></label>
            <textarea
              className="input-field min-h-[72px] resize-y"
              placeholder="Add a description..."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1.5">Priority</label>
              <select className="select-field text-xs" value={priority} onChange={(e) => setPriority(e.target.value as TaskPriority)}>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="critical">Critical</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1.5">Points</label>
              <input
                type="number" min={1} max={21}
                className="input-field text-xs"
                value={points}
                onChange={(e) => setPoints(Number(e.target.value))}
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1.5">Model</label>
              <select className="select-field text-xs" value={model} onChange={(e) => setModel(e.target.value as ModelName)}>
                <option value="auto">Auto</option>
                <option value="opus">Opus</option>
                <option value="sonnet">Sonnet</option>
                <option value="haiku">Haiku</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1.5">Status</label>
              <select className="select-field text-xs" defaultValue={defaultStatus} disabled>
                {COLUMNS.map((c) => <option key={c.status} value={c.status}>{c.label}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1.5">Sprint</label>
              <select
                className="select-field text-xs"
                value={sprintId}
                onChange={(e) => setSprintId(e.target.value)}
              >
                <option value="">No Sprint</option>
                {sprints.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </select>
            </div>
          </div>
        </div>

        <div className="flex gap-2 mt-6">
          <button onClick={handleSave} className="btn-primary flex-1">Create Task</button>
          <button onClick={onClose} className="btn-secondary">Cancel</button>
        </div>
      </div>
    </div>
  )
}

// ─── Edit Task Modal ─────────────────────────────────────────────────────────

function EditTaskModal({
  task,
  onSave,
  onClose,
}: {
  task: Task
  onSave: (updates: Partial<Task>) => void
  onClose: () => void
}) {
  const [title, setTitle] = useState(task.title)
  const [description, setDescription] = useState(task.description ?? '')
  const [priority, setPriority] = useState<TaskPriority>(task.priority)
  const [points, setPoints] = useState(task.storyPoints)
  const [status, setStatus] = useState<TaskStatus>(task.status)

  const handleSave = () => {
    if (!title.trim()) return
    onSave({
      title: title.trim(),
      description: description.trim() || undefined,
      priority,
      storyPoints: points,
      status,
    })
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm animate-fade-in">
      <div className="bg-slate-800 border border-slate-700 rounded-2xl p-6 w-full max-w-md shadow-2xl">
        <div className="flex items-center justify-between mb-5">
          <h2 className="text-base font-semibold text-slate-100">Edit Task</h2>
          <button onClick={onClose} className="btn-ghost p-1.5"><X size={16} /></button>
        </div>

        <div className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1.5">Title</label>
            <input
              autoFocus
              className="input-field"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSave()}
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1.5">Description</label>
            <textarea
              className="input-field min-h-[80px] resize-y"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1.5">Status</label>
              <select className="select-field text-xs" value={status} onChange={(e) => setStatus(e.target.value as TaskStatus)}>
                <option value="backlog">Backlog</option>
                <option value="todo">Todo</option>
                <option value="in_progress">In Progress</option>
                <option value="review">Review</option>
                <option value="done">Done</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1.5">Priority</label>
              <select className="select-field text-xs" value={priority} onChange={(e) => setPriority(e.target.value as TaskPriority)}>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="critical">Critical</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1.5">Points</label>
              <input
                type="number" min={1} max={21}
                className="input-field text-xs"
                value={points}
                onChange={(e) => setPoints(Number(e.target.value))}
              />
            </div>
          </div>
        </div>

        <div className="flex gap-2 mt-6">
          <button onClick={handleSave} className="btn-primary flex-1">Save Changes</button>
          <button onClick={onClose} className="btn-secondary">Cancel</button>
        </div>
      </div>
    </div>
  )
}

// ─── Kanban column ────────────────────────────────────────────────────────────

function KanbanColumn({
  column,
  tasks,
  onMoveTask,
  onAddTask,
  onEditTask,
  onDeleteTask,
}: {
  column: Column
  tasks: Task[]
  onMoveTask: (id: string, status: TaskStatus) => void
  onAddTask: (status: TaskStatus) => void
  onEditTask: (task: Task) => void
  onDeleteTask: (task: Task) => void
}) {
  const [isDragOver, setIsDragOver] = useState(false)

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragOver(true)
  }

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setIsDragOver(false)
    const taskId = e.dataTransfer.getData('taskId')
    if (taskId) onMoveTask(taskId, column.status)
  }

  const totalPoints = tasks.reduce((sum, t) => sum + t.storyPoints, 0)

  return (
    <div className="flex flex-col min-w-[260px] max-w-[300px] flex-1">
      {/* Column header */}
      <div className={`flex items-center gap-2 px-3 py-2.5 mb-3 rounded-xl bg-slate-800 border-b-2 ${column.headerClass}`}>
        <span className={`w-2 h-2 rounded-full ${column.color}`} />
        <span className="text-sm font-semibold text-slate-200">{column.label}</span>
        <span className="ml-auto text-xs font-mono text-slate-500 bg-slate-700/60 px-1.5 py-0.5 rounded">
          {tasks.length}
        </span>
        <span className="text-xs text-slate-600">{totalPoints} pts</span>
        <button
          onClick={() => onAddTask(column.status)}
          className="ml-1 p-0.5 rounded text-slate-500 hover:text-blue-400 hover:bg-blue-500/10 transition-colors"
          title="Add task"
        >
          <Plus size={14} />
        </button>
      </div>

      {/* Drop zone */}
      <div
        className={[
          'flex-1 rounded-xl min-h-[400px] space-y-2 p-2 transition-all duration-150',
          isDragOver ? 'bg-blue-500/5 border border-dashed border-blue-500/40' : 'border border-transparent',
        ].join(' ')}
        onDragOver={handleDragOver}
        onDragLeave={() => setIsDragOver(false)}
        onDrop={handleDrop}
      >
        {tasks.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-24 text-slate-600 text-xs">
            <span>Drop tasks here</span>
          </div>
        ) : (
          tasks.map((task) => (
            <div
              key={task.id}
              draggable
              onDragStart={(e) => e.dataTransfer.setData('taskId', task.id)}
              className="cursor-grab active:cursor-grabbing"
            >
              <TaskCard task={task} onEdit={onEditTask} onDelete={onDeleteTask} />
            </div>
          ))
        )}
      </div>
    </div>
  )
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export function TaskBoard() {
  const getFilteredTasks = useTaskStore((s) => s.getFilteredTasks)
  const moveTask = useTaskStore((s) => s.moveTask)
  const updateTask = useTaskStore((s) => s.updateTask)
  const deleteTask = useTaskStore((s) => s.deleteTask)
  const fetchTasks = useTaskStore((s) => s.fetchTasks)
  const isLoading = useTaskStore((s) => s.isLoading)
  const error = useTaskStore((s) => s.error)
  const lastMoveError = useTaskStore((s) => s.lastMoveError)
  const clearMoveError = useTaskStore((s) => s.clearMoveError)
  const filters = useTaskStore((s) => s.filters)
  const setFilters = useTaskStore((s) => s.setFilters)
  const clearFilters = useTaskStore((s) => s.clearFilters)
  const sprints = useSprintStore((s) => s.sprints)
  const fetchSprints = useSprintStore((s) => s.fetchSprints)
  const activeSprint = sprints.find((s) => s.status === 'active')
  const [addModal, setAddModal] = useState<TaskStatus | null>(null)
  const [editingTask, setEditingTask] = useState<Task | null>(null)
  const [showFilters, setShowFilters] = useState(false)
  const moveErrorTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  useEffect(() => {
    fetchTasks()
    fetchSprints()
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // Auto-dismiss move error banner after 3 seconds
  useEffect(() => {
    if (lastMoveError) {
      if (moveErrorTimerRef.current) clearTimeout(moveErrorTimerRef.current)
      moveErrorTimerRef.current = setTimeout(() => clearMoveError(), 3000)
    }
    return () => {
      if (moveErrorTimerRef.current) clearTimeout(moveErrorTimerRef.current)
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lastMoveError])

  const handleAddTask = (status: TaskStatus) => setAddModal(status)
  const handleEditTask = (task: Task) => setEditingTask(task)
  const handleDeleteTask = (task: Task) => {
    deleteTask(task.id)
  }

  const activeFilterCount = [
    filters.status?.length,
    filters.priority?.length,
    filters.model?.length,
    filters.search,
  ].filter(Boolean).length

  return (
    <div className="flex flex-col h-full animate-fade-in">
      {/* Toolbar */}
      <div className="flex flex-col md:flex-row md:items-center gap-3 px-4 md:px-6 py-3 md:py-4 border-b border-slate-700/80 bg-slate-900/80 backdrop-blur-sm">
        <div className="pl-10 md:pl-0">
          <h1 className="text-lg md:text-xl font-bold text-slate-100">Task Board</h1>
          <p className="text-xs text-slate-500">{activeSprint ? activeSprint.name : 'No active sprint'} · Drag cards to update status</p>
        </div>

        <div className="md:ml-auto flex items-center gap-2 flex-wrap">
          {/* Search */}
          <div className="relative">
            <Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-500" />
            <input
              className="input-field pl-8 w-48 text-xs h-8"
              placeholder="Search tasks..."
              value={filters.search ?? ''}
              onChange={(e) => setFilters({ search: e.target.value || undefined })}
            />
          </div>

          {/* Filter toggle */}
          <button
            onClick={() => setShowFilters(!showFilters)}
            className={`btn-ghost h-8 gap-1.5 ${activeFilterCount > 0 ? 'text-blue-400 bg-blue-500/10' : ''}`}
          >
            <Filter size={14} />
            Filters
            {activeFilterCount > 0 && (
              <span className="text-[10px] bg-blue-500 text-white rounded-full px-1.5 py-0.5">
                {activeFilterCount}
              </span>
            )}
            <ChevronDown size={12} className={showFilters ? 'rotate-180' : ''} />
          </button>

          {activeFilterCount > 0 && (
            <button onClick={clearFilters} className="btn-ghost h-8 text-red-400 hover:text-red-300 hover:bg-red-500/10">
              <X size={14} />
              Clear
            </button>
          )}

          <button onClick={() => handleAddTask('backlog')} className="btn-primary h-8 gap-1.5">
            <Plus size={14} />
            New Task
          </button>
        </div>
      </div>

      {/* Move error banner */}
      {lastMoveError && (
        <div className="flex items-center gap-2 px-6 py-2 bg-red-500/15 border-b border-red-500/30 text-red-300 text-xs">
          <span className="font-medium">Invalid move:</span>
          <span>{lastMoveError}</span>
          <button onClick={clearMoveError} className="ml-auto text-red-400 hover:text-red-200 transition-colors">
            <X size={13} />
          </button>
        </div>
      )}

      {/* Filter bar */}
      {showFilters && (
        <div className="flex flex-wrap items-center gap-4 px-6 py-3 bg-slate-800/60 border-b border-slate-700/60 text-sm">
          <div className="flex items-center gap-2">
            <span className="text-xs text-slate-500 font-medium">Priority:</span>
            {(['low','medium','high','critical'] as TaskPriority[]).map((p) => (
              <button
                key={p}
                onClick={() => {
                  const current = filters.priority ?? []
                  setFilters({ priority: current.includes(p) ? current.filter(x => x !== p) : [...current, p] })
                }}
                className={`text-xs px-2 py-1 rounded capitalize transition-colors ${
                  filters.priority?.includes(p)
                    ? 'bg-blue-600 text-white'
                    : 'bg-slate-700 text-slate-400 hover:bg-slate-600'
                }`}
              >
                {p}
              </button>
            ))}
          </div>
          <div className="flex items-center gap-2">
            <span className="text-xs text-slate-500 font-medium">Model:</span>
            {(['opus','sonnet','haiku','auto'] as ModelName[]).map((m) => (
              <button
                key={m}
                onClick={() => {
                  const current = filters.model ?? []
                  setFilters({ model: current.includes(m) ? current.filter(x => x !== m) : [...current, m] })
                }}
                className={`text-xs px-2 py-1 rounded capitalize transition-colors ${
                  filters.model?.includes(m)
                    ? 'bg-blue-600 text-white'
                    : 'bg-slate-700 text-slate-400 hover:bg-slate-600'
                }`}
              >
                {m}
              </button>
            ))}
          </div>
          <div className="flex items-center gap-2">
            <span className="text-xs text-slate-500 font-medium">Sprint:</span>
            <select
              className="select-field text-xs h-7 py-0"
              value={filters.sprintId ?? ''}
              onChange={(e) => setFilters({ sprintId: e.target.value || undefined })}
            >
              <option value="">All Sprints</option>
              {sprints.map((s) => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </select>
          </div>
        </div>
      )}

      {/* Board */}
      <div className="flex-1 overflow-x-auto overflow-y-hidden">
        {isLoading ? (
          <div className="flex items-center justify-center h-full">
            <p className="text-slate-400">Loading...</p>
          </div>
        ) : error ? (
          <div className="flex items-center justify-center h-full">
            <p className="text-red-400">Error: {error}</p>
          </div>
        ) : (
          <div className="flex gap-4 p-4 md:p-6 h-full min-w-max">
            {COLUMNS.map((col) => (
              <KanbanColumn
                key={col.status}
                column={col}
                tasks={getFilteredTasks().filter((t) => t.status === col.status)}
                onMoveTask={(id, status) => { moveTask(id, status) }}
                onAddTask={handleAddTask}
                onEditTask={handleEditTask}
                onDeleteTask={handleDeleteTask}
              />
            ))}
          </div>
        )}
      </div>

      {/* Add task modal */}
      {addModal && (
        <AddTaskModal
          defaultStatus={addModal}
          onClose={() => setAddModal(null)}
        />
      )}

      {/* Edit task modal */}
      {editingTask && (
        <EditTaskModal
          task={editingTask}
          onSave={(updates) => {
            updateTask(editingTask.id, updates)
            setEditingTask(null)
          }}
          onClose={() => setEditingTask(null)}
        />
      )}
    </div>
  )
}
