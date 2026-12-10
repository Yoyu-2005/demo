import { Car, FilePlus2, FileSearch } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { usePolicies, useClaims } from '@/api/hooks'
import type { ClaimListItem, Policy } from '@/api/types'
import { CardSkeleton } from '@/components/CardSkeleton'
import { EmptyState } from '@/components/EmptyState'
import { ErrorState } from '@/components/ErrorState'
import { InfoTooltip } from '@/components/InfoTooltip'
import { Money } from '@/components/Money'
import { PageHeader } from '@/components/PageHeader'
import { Pagination } from '@/components/Pagination'
import { StatusBadge } from '@/components/StatusBadge'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useAuth } from '@/features/auth/context'
import { formatDate } from '@/lib/format'
import { humanize, STATUS_LABELS, TYPE_LABELS } from '@/lib/labels'
import { useDebounced } from '@/lib/useDebounced'

const PAGE_SIZE = 10
const TABS = [
  'ALL',
  'DRAFT',
  'NEEDS_INFO',
  'UNDER_REVIEW',
  'AUTO_APPROVED',
  'APPROVED',
  'PARTIALLY_APPROVED',
  'REJECTED',
  'SETTLED',
] as const

function PolicyCard({ policy }: { policy: Policy }) {
  return (
    <Card>
      <CardContent className="space-y-3">
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-3">
            <Car className="size-6 text-primary" aria-hidden="true" />
            <div>
              <h3 className="font-semibold">{policy.make_model}</h3>
              <p className="text-sm text-muted-foreground">
                {policy.vehicle_reg} · {policy.policy_number}
              </p>
            </div>
          </div>
          <Badge
            variant="outline"
            className={
              policy.is_active
                ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                : 'border-slate-200 bg-slate-100 text-slate-700'
            }
          >
            {policy.is_active ? 'Active' : 'Inactive'}
          </Badge>
        </div>
        <p className="text-sm">
          IDV{' '}
          <InfoTooltip label="IDV">
            Insured declared value: the most we pay for this car, for example if it is stolen.
          </InfoTooltip>{' '}
          <Money paise={policy.idv_paise} className="font-semibold" />
        </p>
        <div className="flex flex-wrap gap-1.5">
          {policy.addons.length === 0 && <span className="text-xs text-muted-foreground">No add-ons</span>}
          {policy.addons.map((addon) => (
            <Badge key={addon} variant="secondary">
              {humanize(addon)}
            </Badge>
          ))}
        </div>
        <p className="text-xs text-muted-foreground">
          Covered {formatDate(policy.start_date)} to {formatDate(policy.end_date)}
        </p>
      </CardContent>
    </Card>
  )
}

function Policies() {
  const policies = usePolicies()
  if (policies.isPending) return <CardSkeleton />
  if (policies.isError) return <ErrorState message={policies.error.message} onRetry={() => void policies.refetch()} />
  if (policies.data.items.length === 0) {
    return <EmptyState icon={Car} message="You have no policies on this account yet." />
  }
  return (
    <div className="grid gap-4 md:grid-cols-2">
      {policies.data.items.map((policy) => (
        <PolicyCard key={policy.id} policy={policy} />
      ))}
    </div>
  )
}

function Claims() {
  const [status, setStatus] = useState<string>('ALL')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const q = useDebounced(search.trim(), 300)
  const claims = useClaims<ClaimListItem>({
    status: status === 'ALL' ? undefined : status,
    q: q || undefined,
    page,
    page_size: PAGE_SIZE,
  })

  return (
    <div className="space-y-3">
      <Tabs
        value={status}
        onValueChange={(value) => {
          setStatus(value)
          setPage(1)
        }}
      >
        <div className="overflow-x-auto overflow-y-hidden pb-1">
          <TabsList aria-label="Filter claims by status">
            {TABS.map((tab) => (
              <TabsTrigger key={tab} value={tab}>
                {tab === 'ALL' ? 'All' : STATUS_LABELS[tab]}
              </TabsTrigger>
            ))}
          </TabsList>
        </div>
      </Tabs>
      <Input
        aria-label="Search by claim number"
        placeholder="Search by claim number"
        className="max-w-xs bg-card"
        value={search}
        maxLength={40}
        onChange={(event) => {
          setSearch(event.target.value)
          setPage(1)
        }}
      />
      {claims.isPending ? (
        <CardSkeleton />
      ) : claims.isError ? (
        <ErrorState message={claims.error.message} onRetry={() => void claims.refetch()} />
      ) : claims.data.items.length === 0 ? (
        <EmptyState
          icon={FileSearch}
          message={status === 'ALL' && !q ? 'You have not filed any claims yet.' : 'No claims match this filter.'}
          action={
            <Button variant="outline" asChild>
              <Link to="/claims/new">File a claim</Link>
            </Button>
          }
        />
      ) : (
        <>
          <ul className="space-y-2">
            {claims.data.items.map((claim) => (
              <li key={claim.id}>
                <Link
                  to={claim.status === 'DRAFT' ? `/claims/new?claim=${claim.id}` : `/claims/${claim.id}`}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border bg-card p-4 shadow-sm hover:border-indigo-300"
                >
                  <div>
                    <p className="font-medium">{claim.claim_number}</p>
                    <p className="text-sm text-muted-foreground">
                      {TYPE_LABELS[claim.type as keyof typeof TYPE_LABELS]} · {claim.make_model} ·{' '}
                      {formatDate(claim.incident_date)}
                    </p>
                  </div>
                  <div className="flex items-center gap-4">
                    <p className="text-right text-sm">
                      <Money paise={claim.claimed_paise} className="font-medium" />
                      <span className="block text-xs text-muted-foreground">claimed</span>
                    </p>
                    <StatusBadge status={claim.status} />
                  </div>
                </Link>
              </li>
            ))}
          </ul>
          <Pagination page={page} pageSize={PAGE_SIZE} total={claims.data.total} onPage={setPage} />
        </>
      )}
    </div>
  )
}

export function HomePage() {
  const { user } = useAuth()
  return (
    <>
      <PageHeader
        title={`Hello, ${user?.name.split(' ')[0] ?? ''}`}
        description="Your cover and claims in one place."
        actions={
          <Button asChild>
            <Link to="/claims/new">
              <FilePlus2 aria-hidden="true" /> File a claim
            </Link>
          </Button>
        }
      />
      <section className="mb-8 space-y-3">
        <h2 className="text-xl font-semibold">My policies</h2>
        <Policies />
      </section>
      <section className="space-y-3">
        <h2 className="text-xl font-semibold">My claims</h2>
        <Claims />
      </section>
    </>
  )
}
