import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard,
  KanbanSquare,
  Milestone,
  Lightbulb,
  MessageSquare,
  BarChart3,
  Users,
  Settings,
  Zap,
  ChevronRight,
  LogOut,
} from 'lucide-react'
import { useAuthStore } from '@/stores/authStore'

interface NavItem {
  label: string
  to: string
  icon: React.ComponentType<{ className?: string; size?: number }>
  badge?: string
}

const NAV_ITEMS: NavItem[] = [
  { label: 'Dashboard',  to: '/',         icon: LayoutDashboard },
  { label: 'Tasks',      to: '/tasks',    icon: KanbanSquare,   badge: '8' },
  { label: 'Sprints',    to: '/sprints',  icon: Milestone },
  { label: 'Brainstorm', to: '/brainstorm', icon: Lightbulb },
  { label: 'Chat',       to: '/chat',     icon: MessageSquare },
  { label: 'Metrics',    to: '/metrics',  icon: BarChart3 },
  { label: 'Users',      to: '/users',    icon: Users },
  { label: 'Settings',   to: '/settings', icon: Settings },
]

export function Sidebar() {
  const { user, logout } = useAuthStore()

  return (
    <aside className="flex flex-col w-60 min-h-screen bg-slate-900 border-r border-slate-700/80 shrink-0">
      {/* Logo */}
      <div className="flex items-center gap-2.5 px-4 h-14 border-b border-slate-700/80">
        <div className="flex items-center justify-center w-7 h-7 rounded-lg bg-blue-600 shadow-lg shadow-blue-600/30">
          <Zap size={14} className="text-white" />
        </div>
        <span className="font-semibold text-slate-100 tracking-tight">AgentForge</span>
        <span className="ml-auto text-[10px] font-mono bg-blue-500/20 text-blue-400 border border-blue-500/30 px-1.5 py-0.5 rounded">
          v0.1
        </span>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-2 py-4 space-y-0.5">
        <p className="px-3 mb-2 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
          Navigation
        </p>
        {NAV_ITEMS.map(({ label, to, icon: Icon, badge }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              isActive ? 'nav-item-active group' : 'nav-item group'
            }
          >
            <Icon size={16} className="shrink-0" />
            <span className="flex-1">{label}</span>
            {badge && (
              <span className="text-[10px] font-semibold bg-blue-500/20 text-blue-400 border border-blue-500/30 px-1.5 py-0.5 rounded-full">
                {badge}
              </span>
            )}
            <ChevronRight
              size={12}
              className="opacity-0 -translate-x-1 group-hover:opacity-40 group-hover:translate-x-0 transition-all duration-150"
            />
          </NavLink>
        ))}
      </nav>

      {/* User info + Logout */}
      <div className="px-3 py-4 border-t border-slate-700/80">
        <div className="flex items-center gap-2.5 px-2 py-2 rounded-lg bg-slate-800/60">
          <div className="flex items-center justify-center w-7 h-7 rounded-full bg-blue-600/20 text-blue-400 text-xs font-bold">
            {user?.displayName?.charAt(0).toUpperCase() ?? '?'}
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-xs font-medium text-slate-300 truncate">{user?.displayName}</p>
            <p className="text-[10px] text-slate-500 capitalize">{user?.role}</p>
          </div>
          <button
            onClick={logout}
            className="p-1.5 rounded text-slate-500 hover:text-red-400 hover:bg-red-500/10 transition-colors"
            aria-label="Sign out"
          >
            <LogOut size={14} />
          </button>
        </div>
      </div>
    </aside>
  )
}
