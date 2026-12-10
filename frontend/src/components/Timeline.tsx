import type { ClaimEvent } from '@/api/types'
import { formatDateTime, formatRelative } from '@/lib/format'
import { humanize, STATUS_LABELS } from '@/lib/labels'

const ACTORS: Record<string, string> = {
  customer: 'Customer',
  adjuster: 'Claims adjuster',
  system: 'ClaimClear',
}

export function Timeline({ events }: { events: ClaimEvent[] }) {
  return (
    <ol className="space-y-5 border-l pl-5">
      {events.map((event, index) => (
        <li key={event.id} className="relative">
          <span
            aria-hidden="true"
            className={`absolute top-1.5 -left-[1.6rem] size-2.5 rounded-full ${index === events.length - 1 ? 'bg-primary ring-4 ring-indigo-100' : 'bg-slate-300'}`}
          />
          <p className="text-sm font-medium">
            {STATUS_LABELS[event.to_status as keyof typeof STATUS_LABELS] ?? humanize(event.to_status)}
          </p>
          {event.note && <p className="text-sm text-muted-foreground">{event.note}</p>}
          <p className="text-xs text-muted-foreground">
            {ACTORS[event.actor_role.toLowerCase()] ?? humanize(event.actor_role)} ·{' '}
            <time dateTime={event.created_at} title={formatDateTime(event.created_at)}>
              {formatRelative(event.created_at)}
            </time>
          </p>
        </li>
      ))}
    </ol>
  )
}
