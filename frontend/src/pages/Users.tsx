import { useEffect, useState } from 'react'
import { Users as UsersIcon, Shield, Code2, Eye, Trash2 } from 'lucide-react'
import { fetchUsers, AuthUser } from '@/utils/api'
import { useAuthStore } from '@/stores/authStore'
import { del, patch } from '@/utils/api'

const ROLE_STYLES: Record<string, { icon: typeof Shield; color: string; bg: string }> = {
  admin:     { icon: Shield, color: 'text-red-400',     bg: 'bg-red-500/15' },
  developer: { icon: Code2,  color: 'text-blue-400',    bg: 'bg-blue-500/15' },
  viewer:    { icon: Eye,    color: 'text-slate-400',   bg: 'bg-slate-500/15' },
}

export function Users() {
  const [users, setUsers] = useState<AuthUser[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const currentUser = useAuthStore((s) => s.user)

  const loadUsers = async () => {
    setIsLoading(true)
    try {
      const data = await fetchUsers()
      setUsers(data)
      setError(null)
    } catch (e) {
      setError(String(e))
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    loadUsers()
  }, [])

  const handleRoleChange = async (userId: string, newRole: string) => {
    try {
      await patch(`/users/${userId}`, { role: newRole })
      setUsers((prev) => prev.map((u) => (u.id === userId ? { ...u, role: newRole as AuthUser['role'] } : u)))
    } catch (e) {
      setError(String(e))
    }
  }

  const handleToggleActive = async (userId: string, isActive: boolean) => {
    try {
      await patch(`/users/${userId}`, { is_active: !isActive })
      setUsers((prev) => prev.map((u) => (u.id === userId ? { ...u, is_active: !isActive } : u)))
    } catch (e) {
      setError(String(e))
    }
  }

  const handleDelete = async (userId: string, name: string) => {
    if (!window.confirm(`Delete user "${name}"? This cannot be undone.`)) return
    try {
      await del(`/users/${userId}`)
      setUsers((prev) => prev.filter((u) => u.id !== userId))
    } catch (e) {
      setError(String(e))
    }
  }

  if (isLoading) {
    return (
      <div className="p-6 flex items-center justify-center h-full">
        <p className="text-slate-400">Loading...</p>
      </div>
    )
  }

  if (error) {
    return (
      <div className="p-6 flex items-center justify-center h-full">
        <div className="text-center">
          <p className="text-red-400 mb-2">Error: {error}</p>
          <p className="text-xs text-slate-500">User management requires admin role.</p>
        </div>
      </div>
    )
  }

  return (
    <div className="p-6 space-y-6 animate-fade-in">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Users</h1>
        <p className="text-sm text-slate-400 mt-0.5">{users.length} users</p>
      </div>

      <div className="card overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-700/80">
              <th className="text-left px-4 py-3 text-xs text-slate-500 font-medium uppercase tracking-wider">User</th>
              <th className="text-left px-4 py-3 text-xs text-slate-500 font-medium uppercase tracking-wider">Role</th>
              <th className="text-left px-4 py-3 text-xs text-slate-500 font-medium uppercase tracking-wider">Status</th>
              <th className="text-left px-4 py-3 text-xs text-slate-500 font-medium uppercase tracking-wider">Joined</th>
              <th className="text-right px-4 py-3 text-xs text-slate-500 font-medium uppercase tracking-wider">Actions</th>
            </tr>
          </thead>
          <tbody>
            {users.map((user) => {
              const roleStyle = ROLE_STYLES[user.role] || ROLE_STYLES.viewer
              const RoleIcon = roleStyle.icon
              const isSelf = currentUser?.id === user.id

              return (
                <tr key={user.id} className="border-b border-slate-800 last:border-0 hover:bg-slate-800/40">
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-3">
                      <div className="flex items-center justify-center w-8 h-8 rounded-full bg-blue-600/20 text-blue-400 text-xs font-bold">
                        {user.display_name?.charAt(0).toUpperCase() ?? '?'}
                      </div>
                      <div>
                        <p className="font-medium text-slate-200">
                          {user.display_name}
                          {isSelf && <span className="text-[10px] text-slate-500 ml-1.5">(you)</span>}
                        </p>
                        <p className="text-xs text-slate-500">{user.email}</p>
                      </div>
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <select
                      value={user.role}
                      onChange={(e) => handleRoleChange(user.id, e.target.value)}
                      disabled={isSelf}
                      className="text-xs px-2 py-1 rounded bg-slate-800 border border-slate-700 text-slate-300 disabled:opacity-50"
                    >
                      <option value="admin">Admin</option>
                      <option value="developer">Developer</option>
                      <option value="viewer">Viewer</option>
                    </select>
                  </td>
                  <td className="px-4 py-3">
                    <button
                      onClick={() => handleToggleActive(user.id, user.is_active)}
                      disabled={isSelf}
                      className={`text-[10px] px-2 py-0.5 rounded font-medium cursor-pointer disabled:cursor-not-allowed disabled:opacity-50 ${
                        user.is_active
                          ? 'bg-emerald-500/15 text-emerald-400'
                          : 'bg-red-500/15 text-red-400'
                      }`}
                    >
                      {user.is_active ? 'Active' : 'Disabled'}
                    </button>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-500">
                    {new Date(user.created_at).toLocaleDateString()}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {!isSelf && (
                      <button
                        onClick={() => handleDelete(user.id, user.display_name)}
                        className="p-1.5 rounded text-slate-600 hover:text-red-400 hover:bg-red-500/10 transition-colors"
                      >
                        <Trash2 size={14} />
                      </button>
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
