import { Clock, Cpu, Tag, Pencil, Trash2 } from 'lucide-react'
import type { Task, TaskPriority, TaskStatus, ModelName } from '@/types'
import { useAuthStore } from '@/stores/authStore'

// ─── Badge helpers ────────────────────────────────────────────────────────────

const PRIORITY_STYLES: Record<TaskPriority, string> = {
  low:      'badge-slate',
  medium:   'badge-yellow',
  high:     'badge-red',
  critical: 'bg-red-600/30 text-red-200 border border-red-600/50 badge',
}

const STATUS_STYLES: Record<TaskStatus, string> = {
  backlog:     'badge-slate',
  todo:        'badge-blue',
  in_progress: 'badge-yellow',
  review:      'badge-purple',
  done:        'badge-green',
}

const STATUS_LABELS: Record<TaskStatus, string> = {
  backlog:     'Backlog',
  todo:        'Todo',
  in_progress: 'In Progress',
  review:      'Review',
  done:        'Done',
}

const MODEL_STYLES: Record<ModelName, { pill: string; label: string }> = {
  opus:   { pill: 'bg-purple-500/20 text-purple-300 border border-purple-500/30', label: 'Opus' },
  sonnet: { pill: 'bg-blue-500/20 text-blue-300 border border-blue-500/30',       label: 'Sonnet' },
  haiku:  { pill: 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30', label: 'Haiku' },
  auto:   { pill: 'bg-slate-600/50 text-slate-300 border border-slate-600',        label: 'Auto' },
}

// ─── Component ────────────────────────────────────────────────────────────────

interface TaskCardProps {
  task: Task
  onClick?: (task: Task) => void
  onEdit?: (task: Task) => void
  onDelete?: (task: Task) => void
  /** Show a compact variant (no description, fewer tags) */
  compact?: boolean
}

export function TaskCard({ task, onClick, onEdit, onDelete, compact = false }: TaskCardProps) {
  const canEdit = useAuthStore((s) => s.canEditTask)(task.assignee)
  const modelMeta = task.assignedModel ? MODEL_STYLES[task.assignedModel] : null

  const relativeTime = (iso: string) => {
    const diff = Date.now() - new Date(iso).getTime()
    const mins = Math.floor(diff / 60_000)
    if (mins < 60)    return `${mins}m ago`
    const hrs = Math.floor(diff / 3_600_000)
    if (hrs < 24)     return `${hrs}h ago`
    const days = Math.floor(diff / 86_400_000)
    return `${days}d ago`
  }

  return (
    <div
      className={[
        'group relative bg-slate-800 border border-slate-700 rounded-xl p-3.5',
        'transition-all duration-200 cursor-pointer',
        'hover:border-slate-600 hover:shadow-lg hover:shadow-black/20 hover:-translate-y-0.5',
        task.status === 'done' ? 'opacity-60' : '',
      ].join(' ')}
      onClick={() => onClick?.(task)}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => e.key === 'Enter' && onClick?.(task)}
      aria-label={`Task: ${task.title}`}
    >
      {/* Priority stripe */}
      <div
        className={[
          'absolute left-0 top-3 bottom-3 w-0.5 rounded-full',
          task.priority === 'critical' ? 'bg-red-500' :
          task.priority === 'high'     ? 'bg-orange-500' :
          task.priority === 'medium'   ? 'bg-yellow-500' :
                                          'bg-slate-600',
        ].join(' ')}
      />

      {/* Header row */}
      <div className="flex items-start justify-between gap-2 pl-2">
        <p className={[
          'text-sm font-medium text-slate-200 leading-snug flex-1',
          task.status === 'done' ? 'line-through text-slate-500' : '',
        ].join(' ')}>
          {task.title}
        </p>
        <span className={PRIORITY_STYLES[task.priority]}>
          {task.priority}
        </span>
      </div>

      {/* Description (non-compact) */}
      {!compact && task.description && (
        <p className="mt-1.5 pl-2 text-xs text-slate-500 line-clamp-2 leading-relaxed">
          {task.description}
        </p>
      )}

      {/* Tags */}
      {!compact && task.tags.length > 0 && (
        <div className="flex flex-wrap gap-1 mt-2 pl-2">
          {task.tags.slice(0, 3).map((tag) => (
            <span key={tag} className="inline-flex items-center gap-1 text-[10px] px-1.5 py-0.5 rounded bg-slate-700/80 text-slate-400">
              <Tag size={9} />
              {tag}
            </span>
          ))}
          {task.tags.length > 3 && (
            <span className="text-[10px] px-1.5 py-0.5 rounded bg-slate-700/80 text-slate-500">
              +{task.tags.length - 3}
            </span>
          )}
        </div>
      )}

      {/* Footer row */}
      <div className="flex items-center justify-between mt-2.5 pl-2">
        <div className="flex items-center gap-2">
          {/* Story points */}
          <span className="text-[11px] font-mono font-semibold text-slate-400 bg-slate-700/60 px-1.5 py-0.5 rounded">
            {task.storyPoints} pt{task.storyPoints !== 1 ? 's' : ''}
          </span>

          {/* Status badge */}
          <span className={STATUS_STYLES[task.status]}>
            {STATUS_LABELS[task.status]}
          </span>
        </div>

        <div className="flex items-center gap-2">
          {/* Model indicator */}
          {modelMeta && (
            <span className={`inline-flex items-center gap-1 text-[10px] px-1.5 py-0.5 rounded ${modelMeta.pill}`}>
              <Cpu size={9} />
              {modelMeta.label}
            </span>
          )}

          {/* Updated time */}
          <span className="flex items-center gap-1 text-[10px] text-slate-600">
            <Clock size={9} />
            {relativeTime(task.updatedAt)}
          </span>

          {/* Edit / Delete buttons */}
          {canEdit && (
            <div className="flex gap-0.5 ml-1">
              {onEdit && (
                <button
                  onClick={(e) => { e.stopPropagation(); onEdit(task) }}
                  className="p-1 rounded text-slate-500 hover:text-blue-400 hover:bg-blue-500/10 transition-colors"
                  aria-label="Edit task"
                >
                  <Pencil size={12} />
                </button>
              )}
              {onDelete && (
                <button
                  onClick={(e) => { e.stopPropagation(); onDelete(task) }}
                  className="p-1 rounded text-slate-500 hover:text-red-400 hover:bg-red-500/10 transition-colors"
                  aria-label="Delete task"
                >
                  <Trash2 size={12} />
                </button>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
