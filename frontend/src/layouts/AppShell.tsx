import { FilePlus2, Home, ListChecks, LogOut, Menu, ShieldCheck } from 'lucide-react'
import { useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'

import { Button } from '@/components/ui/button'
import { Sheet, SheetContent, SheetDescription, SheetTitle, SheetTrigger } from '@/components/ui/sheet'
import { useAuth } from '@/features/auth/context'

const NAV = {
  customer: [
    { to: '/', label: 'Home', icon: Home },
    { to: '/claims/new', label: 'File a claim', icon: FilePlus2 },
  ],
  adjuster: [{ to: '/adjuster', label: 'Claims queue', icon: ListChecks }],
}

function pageTitle(path: string): string {
  if (path === '/') return 'Home'
  if (path === '/claims/new') return 'New claim'
  if (path === '/adjuster') return 'Claims queue'
  if (path.startsWith('/adjuster/')) return 'Claim review'
  return 'Claim details'
}

function Brand() {
  return (
    <p className="flex items-center gap-2 text-base font-semibold">
      <ShieldCheck className="size-5 text-primary" aria-hidden="true" />
      ClaimClear
    </p>
  )
}

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const { user, logout } = useAuth()
  const items = user?.role === 'adjuster' ? NAV.adjuster : NAV.customer
  return (
    <div className="flex h-full flex-col gap-6 p-4">
      <Brand />
      <nav aria-label="Main" className="space-y-1">
        {items.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end
            onClick={onNavigate}
            className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium hover:bg-muted aria-[current=page]:bg-sidebar-accent aria-[current=page]:text-sidebar-accent-foreground"
          >
            <Icon className="size-4" aria-hidden="true" />
            {label}
          </NavLink>
        ))}
      </nav>
      <div className="mt-auto space-y-2 border-t pt-4">
        <p className="truncate text-sm font-medium">{user?.name}</p>
        <p className="truncate text-xs text-muted-foreground">{user?.email}</p>
        <Button variant="outline" size="sm" className="w-full" onClick={logout}>
          <LogOut aria-hidden="true" /> Log out
        </Button>
      </div>
    </div>
  )
}

export function AppShell() {
  const [open, setOpen] = useState(false)
  const { pathname } = useLocation()
  return (
    <div className="min-h-screen md:flex">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-card focus:p-2">
        Skip to content
      </a>
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 border-r bg-sidebar md:block">
        <Sidebar />
      </aside>
      <header className="sticky top-0 z-20 flex items-center gap-3 border-b bg-sidebar px-4 py-2 md:hidden">
        <Sheet open={open} onOpenChange={setOpen}>
          <SheetTrigger asChild>
            <Button variant="ghost" size="icon" aria-label="Open menu">
              <Menu />
            </Button>
          </SheetTrigger>
          <SheetContent side="left" className="w-64">
            <SheetTitle className="sr-only">Menu</SheetTitle>
            <SheetDescription className="sr-only">Main navigation</SheetDescription>
            <Sidebar onNavigate={() => setOpen(false)} />
          </SheetContent>
        </Sheet>
        <p className="text-base font-semibold">{pageTitle(pathname)}</p>
      </header>
      <main id="main" className="min-w-0 flex-1 p-4 md:p-8">
        <div className="mx-auto max-w-[1200px]">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
