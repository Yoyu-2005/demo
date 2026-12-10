import { ListChecks } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { useAnalytics, useClaims } from '@/api/hooks'
import type { AdjusterClaimListItem } from '@/api/types'
import { CardSkeleton } from '@/components/CardSkeleton'
import { EmptyState } from '@/components/EmptyState'
import { ErrorState } from '@/components/ErrorState'
import { InfoTooltip } from '@/components/InfoTooltip'
import { Money } from '@/components/Money'
import { PageHeader } from '@/components/PageHeader'
import { Pagination } from '@/components/Pagination'
import { RiskBadge } from '@/components/RiskBadge'
import { SlaCountdown } from '@/components/Sla'
import { StatusBadge } from '@/components/StatusBadge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { STATUS_LABELS, TYPE_LABELS } from '@/lib/labels'

const PAGE_SIZE = 20
const percent = (value: number | null) => (value === null ? '—' : `${Math.round(value * 100)}%`)

function Kpis() {
  const analytics = useAnalytics()
  if (analytics.isError) {
    return <ErrorState message={analytics.error.message} onRetry={() => void analytics.refetch()} />
  }
  const data = analytics.data
  const tiles = [
    { label: 'Total claims', value: data?.total_claims, help: 'All claims on the platform.' },
    {
      label: 'Auto-approval rate',
      value: data && percent(data.auto_approval_rate),
      help: 'Share of processed claims approved without manual review.',
    },
    {
      label: 'Avg turnaround',
      value: data && (data.avg_turnaround_hours === null ? '—' : `${data.avg_turnaround_hours.toFixed(1)} h`),
      help: 'Average hours from submission to a decision.',
    },
    {
      label: 'AI–human agreement',
      value: data && percent(data.ai_agreement_rate),
      help: 'How often adjusters decide the way the AI recommended.',
    },
  ]
  return (
    <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {tiles.map((tile) => (
        <Card key={tile.label}>
          <CardContent>
            <dt className="text-sm text-muted-foreground">
              {tile.label} <InfoTooltip label={tile.label}>{tile.help}</InfoTooltip>
            </dt>
            <dd className="text-2xl font-semibold">{tile.value ?? <Skeleton className="h-8 w-16" />}</dd>
          </CardContent>
        </Card>
      ))}
    </dl>
  )
}

function Filter({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: string
  options: Record<string, string>
  onChange: (value: string) => void
}) {
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger aria-label={label} className="w-48 bg-card">
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {Object.entries(options).map(([key, text]) => (
          <SelectItem key={key} value={key}>
            {text}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}

const STATUS_OPTIONS = { ALL: 'All statuses', ...STATUS_LABELS }
const RISK_OPTIONS = { ALL: 'All risk levels', HIGH: 'High risk', MEDIUM: 'Medium risk', LOW: 'Low risk' }
const TYPE_OPTIONS = { ALL: 'All types', ...TYPE_LABELS }

const cell =
  'max-md:flex max-md:justify-between max-md:gap-4 max-md:py-1 max-md:before:text-muted-foreground max-md:before:content-[attr(data-label)]'

const INITIAL = { status: 'UNDER_REVIEW', risk: 'ALL', type: 'ALL' }

export function QueuePage() {
  const [filters, setFilters] = useState(INITIAL)
  const [page, setPage] = useState(1)
  const pick = (value: string) => (value === 'ALL' ? undefined : value)
  const claims = useClaims<AdjusterClaimListItem>({
    status: pick(filters.status),
    risk: pick(filters.risk),
    type: pick(filters.type),
    sort: 'risk',
    page,
    page_size: PAGE_SIZE,
  })
  const change = (key: keyof typeof INITIAL) => (value: string) => {
    setFilters((current) => ({ ...current, [key]: value }))
    setPage(1)
  }

  return (
    <>
      <PageHeader title="Claims queue" description="Highest risk first, then oldest." />
      <div className="space-y-4">
        <Kpis />
        <div className="flex flex-wrap gap-2">
          <Filter label="Status" value={filters.status} options={STATUS_OPTIONS} onChange={change('status')} />
          <Filter label="Risk level" value={filters.risk} options={RISK_OPTIONS} onChange={change('risk')} />
          <Filter label="Claim type" value={filters.type} options={TYPE_OPTIONS} onChange={change('type')} />
        </div>
        {claims.isPending ? (
          <CardSkeleton rows={8} />
        ) : claims.isError ? (
          <ErrorState message={claims.error.message} onRetry={() => void claims.refetch()} />
        ) : claims.data.items.length === 0 ? (
          <EmptyState
            icon={ListChecks}
            message="No claims match these filters."
            action={
              <Button
                variant="outline"
                onClick={() => {
                  setFilters({ status: 'ALL', risk: 'ALL', type: 'ALL' })
                  setPage(1)
                }}
              >
                Show all claims
              </Button>
            }
          />
        ) : (
          <div>
            <div className="rounded-xl border bg-card shadow-sm">
              <Table>
                <TableHeader className="max-md:sr-only">
                  <TableRow>
                    {['Claim', 'Customer', 'Type', 'Claimed', 'Risk', 'Status', 'SLA', 'Assigned to'].map((head) => (
                      <TableHead key={head}>{head}</TableHead>
                    ))}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {claims.data.items.map((claim) => (
                    <TableRow key={claim.id} className="max-md:block max-md:py-2">
                      <TableCell data-label="Claim" className={cell}>
                        <Link
                          to={`/adjuster/claims/${claim.id}`}
                          className="font-medium text-primary underline-offset-4 hover:underline"
                        >
                          {claim.claim_number}
                        </Link>
                      </TableCell>
                      <TableCell data-label="Customer" className={cell}>
                        {claim.customer_name}
                      </TableCell>
                      <TableCell data-label="Type" className={cell}>
                        {TYPE_LABELS[claim.type as keyof typeof TYPE_LABELS]}
                      </TableCell>
                      <TableCell data-label="Claimed" className={cell}>
                        <Money paise={claim.claimed_paise} />
                      </TableCell>
                      <TableCell data-label="Risk" className={cell}>
                        <RiskBadge level={claim.risk_level} score={claim.risk_score} />
                      </TableCell>
                      <TableCell data-label="Status" className={cell}>
                        <StatusBadge status={claim.status} />
                      </TableCell>
                      <TableCell data-label="SLA" className={cell}>
                        <SlaCountdown due={claim.sla_due_at} />
                      </TableCell>
                      <TableCell data-label="Assigned to" className={cell}>
                        {claim.assigned_adjuster_name ?? 'Unassigned'}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
            <Pagination page={page} pageSize={PAGE_SIZE} total={claims.data.total} onPage={setPage} />
          </div>
        )}
      </div>
    </>
  )
}
