import { Navigate, Outlet } from 'react-router-dom'

import { ErrorState } from '@/components/ErrorState'
import { Skeleton } from '@/components/ui/skeleton'

import { homePath, useAuth } from './context'

export function RequireRole({ role }: { role: 'customer' | 'adjuster' }) {
  const { user, loading, error, retry } = useAuth()
  if (loading) {
    return (
      <div className="space-y-4 p-8" aria-label="Loading">
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-48 w-full" />
      </div>
    )
  }
  if (error) return <ErrorState message={error.message} onRetry={retry} />
  if (!user) return <Navigate to="/login" replace />
  if (user.role !== role) return <Navigate to={homePath(user.role)} replace />
  return <Outlet />
}
