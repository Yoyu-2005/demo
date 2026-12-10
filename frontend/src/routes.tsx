import { createBrowserRouter, Navigate } from 'react-router-dom'

import { ClaimDetailPage } from '@/features/claims/ClaimDetailPage'
import { NewClaimPage } from '@/features/claims/NewClaimPage'
import { LoginPage } from '@/features/auth/LoginPage'
import { RequireRole } from '@/features/auth/RequireRole'
import { QueuePage } from '@/features/adjuster/QueuePage'
import { ReviewPage } from '@/features/adjuster/ReviewPage'
import { HomePage } from '@/features/policies/HomePage'
import { AppShell } from '@/layouts/AppShell'

export const router = createBrowserRouter([
  { path: '/login', element: <LoginPage /> },
  {
    element: <RequireRole role="customer" />,
    children: [
      {
        element: <AppShell />,
        children: [
          { path: '/', element: <HomePage /> },
          { path: '/claims/new', element: <NewClaimPage /> },
          { path: '/claims/:id', element: <ClaimDetailPage /> },
        ],
      },
    ],
  },
  {
    element: <RequireRole role="adjuster" />,
    children: [
      {
        element: <AppShell />,
        children: [
          { path: '/adjuster', element: <QueuePage /> },
          { path: '/adjuster/claims/:id', element: <ReviewPage /> },
        ],
      },
    ],
  },
  { path: '*', element: <Navigate to="/" replace /> },
])
