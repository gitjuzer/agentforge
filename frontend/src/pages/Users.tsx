import { useEffect, useState } from 'react'
import { Shield, Code2, Eye, Trash2, Plus, Pencil, X } from 'lucide-react'
import { fetchUsers, AuthUser, register } from '@/utils/api'
import { useAuthStore } from '@/stores/authStore'
import { del, patch } from '@/utils/api'

const ROLE_STYLES: Record<string, { icon: typeof Shield; color: string; bg: string }> = {
  admin:     { icon: Shield, color: 'text-red-400',     bg: 'bg-red-500/15' },
  developer: { icon: Code2,  color: 'text-blue-400',    bg: 'bg-blue-500/15' },
  viewer:    { icon: Eye,    color: 'text-slate-400',   bg: 'bg-slate-500/15' },
}

// ─── Add User Modal ─────────────────────────────────────────────────────────

function AddUserModal({ onClose, onCreated }: {
  onClose: () => void
  onCreated: () => void
}) {
  const [email, setEmail] = useState('')
  const [displayName, setDisplayName] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState('developer')
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!email || !displayName || !password) return
    setSaving(true)
    setError(null)
    try {
      // Register creates the user
      const resp = await register({ email, password, display_name: displayName })
      // If role isn't developer (default), update it
      if (role !== 'developer') {
        try {
          await patch(`/users/${resp.user.id}`, { role })
        } catch {
          // Role update failed — warn the admin
          setError(`User created but role could not be set to ${role}. Please update manually.`)
          setSaving(false)
          return
        }
      }
      onCreated()
      onClose()
    } catch (e: any) {
      setError(e?.message || String(e))
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60">
      <form onSubmit={handleSubmit} className="card w-full max-w-md mx-4 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold text-slate-100">Add User</h2>
          <button type="button" onClick={onClose} className="p-1 text-slate-500 hover:text-slate-300">
            <X size={16} />
          </button>
        </div>

        {error && <p className="text-xs text-red-400 bg-red-500/10 px-3 py-2 rounded">{error}</p>}

        <div>
          <label className="text-xs text-slate-400 block mb-1">Display Name</label>
          <input
            className="input-field w-full"
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
            placeholder="Jane Smith"
            autoFocus
          />
        </div>

        <div>
          <label className="text-xs text-slate-400 block mb-1">Email</label>
          <input
            type="email"
            className="input-field w-full"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="jane@agentforge.dev"
          />
        </div>

        <div>
          <label className="text-xs text-slate-400 block mb-1">Password</label>
          <input
            type="password"
            className="input-field w-full"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Min 8 characters"
          />
        </div>

        <div>
          <label className="text-xs text-slate-400 block mb-1">Role</label>
          <select
            value={role}
            onChange={(e) => setRole(e.target.value as 'admin' | 'developer' | 'viewer')}
            className="input-field w-full"
          >
            <option value="admin">Admin</option>
            <option value="developer">Developer</option>
            <option value="viewer">Viewer</option>
          </select>
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <button type="button" onClick={onClose} className="btn-secondary">Cancel</button>
          <button
            type="submit"
            disabled={!email || !displayName || !password || password.length < 8 || saving}
            className="btn-primary"
          >
            {saving ? 'Creating...' : 'Create User'}
          </button>
        </div>
      </form>
    </div>
  )
}

// ─── Edit User Modal ────────────────────────────────────────────────────────

function EditUserModal({ user, onClose, onSaved }: {
  user: AuthUser
  onClose: () => void
  onSaved: () => void
}) {
  const [displayName, setDisplayName] = useState(user.display_name)
  const [nickname, setNickname] = useState(user.nickname || '')
  const [role, setRole] = useState(user.role)
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)
  const currentUser = useAuthStore((s) => s.user)
  const isSelf = currentUser?.id === user.id

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    setError(null)
    try {
      const updates: Record<string, unknown> = {}
      if (displayName !== user.display_name) updates.display_name = displayName
      if (nickname !== (user.nickname || '')) updates.nickname = nickname || null
      if (role !== user.role && !isSelf) updates.role = role
      if (Object.keys(updates).length > 0) {
        await patch(`/users/${user.id}`, updates)
      }
      onSaved()
      onClose()
    } catch (e: any) {
      setError(e?.message || String(e))
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60">
      <form onSubmit={handleSubmit} className="card w-full max-w-md mx-4 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold text-slate-100">Edit User</h2>
          <button type="button" onClick={onClose} className="p-1 text-slate-500 hover:text-slate-300">
            <X size={16} />
          </button>
        </div>

        {error && <p className="text-xs text-red-400 bg-red-500/10 px-3 py-2 rounded">{error}</p>}

        <div>
          <label className="text-xs text-slate-400 block mb-1">Email</label>
          <p className="text-sm text-slate-500 px-3 py-2 bg-slate-800/50 rounded">{user.email}</p>
        </div>

        <div>
          <label className="text-xs text-slate-400 block mb-1">Display Name</label>
          <input
            className="input-field w-full"
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
            autoFocus
          />
        </div>

        <div>
          <label className="text-xs text-slate-400 block mb-1">Nickname (shown in brainstorming)</label>
          <input
            className="input-field w-full"
            value={nickname}
            onChange={(e) => setNickname(e.target.value)}
            placeholder="Short name, e.g. Alex"
            maxLength={50}
          />
        </div>

        <div>
          <label className="text-xs text-slate-400 block mb-1">Role</label>
          <select
            value={role}
            onChange={(e) => setRole(e.target.value as 'admin' | 'developer' | 'viewer')}
            disabled={isSelf}
            className="input-field w-full disabled:opacity-50"
          >
            <option value="admin">Admin</option>
            <option value="developer">Developer</option>
            <option value="viewer">Viewer</option>
          </select>
          {isSelf && <p className="text-[10px] text-slate-600 mt-1">Cannot change your own role</p>}
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <button type="button" onClick={onClose} className="btn-secondary">Cancel</button>
          <button type="submit" disabled={saving} className="btn-primary">
            {saving ? 'Saving...' : 'Save Changes'}
          </button>
        </div>
      </form>
    </div>
  )
}

// ─── Main Page ──────────────────────────────────────────────────────────────

export function Users() {
  const [users, setUsers] = useState<AuthUser[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [showAddModal, setShowAddModal] = useState(false)
  const [editingUser, setEditingUser] = useState<AuthUser | null>(null)
  const currentUser = useAuthStore((s) => s.user)
  const { hasRole } = useAuthStore()
  const isAdmin = hasRole('admin')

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
    if (isAdmin) loadUsers()
  }, [isAdmin])

  if (!isAdmin) {
    return (
      <div className="p-6 flex items-center justify-center h-full">
        <div className="text-center">
          <Shield size={32} className="text-red-400 mx-auto mb-3" />
          <p className="text-slate-300 font-medium">Access Denied</p>
          <p className="text-sm text-slate-500 mt-1">Only administrators can manage users.</p>
        </div>
      </div>
    )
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
    <div className="p-4 md:p-6 space-y-6 animate-fade-in">
      <div className="flex items-center justify-between">
        <div className="pl-10 md:pl-0">
          <h1 className="text-xl md:text-2xl font-bold text-slate-100">Users</h1>
          <p className="text-sm text-slate-400 mt-0.5">{users.length} users</p>
        </div>
        <button onClick={() => setShowAddModal(true)} className="btn-primary flex items-center gap-1.5">
          <Plus size={14} /> Add User
        </button>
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
                    <span className={`text-xs px-2 py-1 rounded font-medium ${roleStyle.bg} ${roleStyle.color}`}>
                      <RoleIcon size={10} className="inline mr-1" />
                      {user.role}
                    </span>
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
                    <div className="flex items-center justify-end gap-1">
                      <button
                        onClick={() => setEditingUser(user)}
                        className="p-1.5 rounded text-slate-600 hover:text-blue-400 hover:bg-blue-500/10 transition-colors"
                        title="Edit user"
                      >
                        <Pencil size={14} />
                      </button>
                      {!isSelf && (
                        <button
                          onClick={() => handleDelete(user.id, user.display_name)}
                          className="p-1.5 rounded text-slate-600 hover:text-red-400 hover:bg-red-500/10 transition-colors"
                          title="Delete user"
                        >
                          <Trash2 size={14} />
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      {showAddModal && (
        <AddUserModal onClose={() => setShowAddModal(false)} onCreated={loadUsers} />
      )}

      {editingUser && (
        <EditUserModal user={editingUser} onClose={() => setEditingUser(null)} onSaved={loadUsers} />
      )}
    </div>
  )
}
