import { ShieldCheck } from 'lucide-react'
import { NavLink, Outlet } from 'react-router-dom'

export function AppShell() {
  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <aside className="border-b border-border bg-sidebar p-4 md:w-60 md:border-r md:border-b-0">
        <p className="flex items-center gap-2 text-base font-semibold">
          <ShieldCheck className="size-5 text-primary" aria-hidden="true" />
          ClaimClear
        </p>
        <nav aria-label="Main" className="mt-4">
          <NavLink
            to="/"
            className="block rounded-lg px-3 py-2 text-sm font-medium aria-[current=page]:bg-sidebar-accent aria-[current=page]:text-sidebar-accent-foreground"
          >
            Home
          </NavLink>
        </nav>
      </aside>
      <main className="flex-1 p-4 md:p-8">
        <div className="mx-auto max-w-[1200px]">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
