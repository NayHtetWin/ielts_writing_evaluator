import { useEffect, useState } from 'react'
import { Navigate, Outlet } from 'react-router-dom'
import { sessionStore } from '../../lib/session'
import type { AuthSession } from '../../types'
import { isAdminRole } from '../../types'

export function AdminRoute() {
  const [session, setSession] = useState<AuthSession | null>(() => sessionStore.get())

  useEffect(() => sessionStore.subscribe(setSession), [])

  if (!session) {
    return <Navigate to="/" replace />
  }
  if (!isAdminRole(session.user.role)) {
    return <Navigate to="/" replace />
  }
  return <Outlet />
}
