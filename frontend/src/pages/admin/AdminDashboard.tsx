import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { RefreshCw } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Page, PageHeader } from '@/components/layout/AppLayout'
import { Button } from '@/components/ui/button'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/disclosure'
import { Badge, EmptyState, ErrorState, Notice, Skeleton } from '@/components/ui/feedback'
import { Select } from '@/components/ui/form'
import { cn } from '@/lib/utils'
import { errorMessage } from '@/services/api'
import { endpoints } from '@/services/endpoints'
import { dateTime, rupees } from '@/utils/format'

function Stat({
  label,
  value,
  tone,
}: {
  label: string
  value: string | number
  tone?: 'bad' | 'warn'
}) {
  return (
    <div
      className="border-l-4 border-leaf pl-3 data-[tone=bad]:border-alert data-[tone=warn]:border-turmeric"
      data-tone={tone}
    >
      <dt className="text-sm text-ink-muted">{label}</dt>
      <dd className="text-3xl font-bold figures">{value}</dd>
    </div>
  )
}

const statusTone = (s: string) =>
  (['failed', 'rejected'].includes(s) ? 'bad' : s === 'partial' ? 'stale' : 'good') as
    'bad' | 'stale' | 'good'

function Overview() {
  const { t, i18n } = useTranslation()
  const qc = useQueryClient()
  const dash = useQuery({
    queryKey: ['admin', 'dashboard'],
    queryFn: endpoints.adminDashboard,
    refetchInterval: 60_000,
  })
  const refresh = useMutation({
    mutationFn: endpoints.refreshPrices,
    onSuccess: () => setTimeout(() => qc.invalidateQueries({ queryKey: ['admin'] }), 3000),
  })
  const d = dash.data
  if (dash.isError) return <ErrorState error={dash.error} onRetry={() => void dash.refetch()} />
  if (!d) return <Skeleton className="h-64" />
  const sms = d.sms_last_24h
  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center gap-3">
        <Button onClick={() => refresh.mutate()} disabled={refresh.isPending}>
          <RefreshCw aria-hidden /> {t('admin.refresh')}
        </Button>
        <Badge tone={d.sms_mode === 'live' ? 'bad' : 'neutral'}>SMS: {d.sms_mode}</Badge>
        {refresh.data && (
          <span role="status" className="text-sm">
            {refresh.data.message}
          </span>
        )}
        {refresh.isError && (
          <span className="text-sm text-alert">{errorMessage(refresh.error)}</span>
        )}
      </div>
      <dl className="grid grid-cols-2 gap-6 md:grid-cols-4">
        <Stat label="Registered farmers" value={d.total_farmers} />
        <Stat label="Verified farmers" value={d.verified_farmers} />
        <Stat label="Active subscriptions" value={d.active_subscriptions} />
        <Stat
          label="Pending reports"
          value={d.pending_reports}
          tone={d.pending_reports ? 'warn' : undefined}
        />
        <Stat label="Markets covered" value={d.markets_covered} />
        <Stat label="Crops covered" value={d.commodities_covered} />
        <Stat label="Price records" value={d.price_records.toLocaleString('en-IN')} />
        <Stat
          label="Stale markets"
          value={d.stale_markets}
          tone={d.stale_markets ? 'warn' : undefined}
        />
      </dl>
      {d.demo_price_records > 0 && (
        <Notice tone="warning">{t('admin.demoNote', { count: d.demo_price_records })}</Notice>
      )}
      <section>
        <h2 className="mb-3 text-xl font-bold">SMS, last 24 hours</h2>
        <dl className="grid grid-cols-2 gap-6 md:grid-cols-5">
          <Stat label="Sent" value={sms.sent ?? 0} />
          <Stat label="Delivered" value={sms.delivered ?? 0} />
          <Stat
            label="Failed"
            value={(sms.failed ?? 0) + (sms.rejected ?? 0)}
            tone={sms.failed ? 'bad' : undefined}
          />
          <Stat label="Queued" value={sms.queued ?? 0} />
          <Stat
            label="Estimated cost"
            value={rupees(d.sms_estimated_cost_last_24h, i18n.language)}
          />
        </dl>
      </section>
      <section>
        <h2 className="mb-3 text-xl font-bold">Latest ingestion</h2>
        {d.latest_ingestion ? (
          <p className="figures">
            <Badge tone={statusTone(d.latest_ingestion.status)}>{d.latest_ingestion.status}</Badge>{' '}
            {d.latest_ingestion.source}, {dateTime(d.latest_ingestion.started_at, i18n.language)}:{' '}
            {d.latest_ingestion.records_inserted} inserted, {d.latest_ingestion.records_updated}{' '}
            updated, {d.latest_ingestion.records_rejected} rejected
            {d.latest_ingestion.error_message && (
              <span className="block text-alert">{d.latest_ingestion.error_message}</span>
            )}
          </p>
        ) : (
          <EmptyState>No ingestion has run yet.</EmptyState>
        )}
      </section>
    </div>
  )
}

function Table({ head, children }: { head: string[]; children: React.ReactNode }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[44rem] border-collapse text-left text-sm">
        <thead>
          <tr className="border-b-2 border-ink">
            {head.map((h) => (
              <th key={h} scope="col" className="py-2 pr-3 font-semibold">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="figures">{children}</tbody>
      </table>
    </div>
  )
}

function Ingestion() {
  const { i18n } = useTranslation()
  const q = useQuery({ queryKey: ['admin', 'ingestion'], queryFn: endpoints.adminIngestion })
  if (!q.data) return q.isError ? <ErrorState error={q.error} /> : <Skeleton className="h-64" />
  if (!q.data.length) return <EmptyState>No ingestion runs yet.</EmptyState>
  return (
    <Table
      head={[
        'Started',
        'Source',
        'Trigger',
        'Status',
        'Fetched',
        'Inserted',
        'Updated',
        'Rejected',
        'Notes',
      ]}
    >
      {q.data.map((l) => (
        <tr key={l.id} className="border-b border-rule align-top">
          <td className="py-2 pr-3">{dateTime(l.started_at, i18n.language)}</td>
          <td className="py-2 pr-3">{l.source}</td>
          <td className="py-2 pr-3">{l.trigger}</td>
          <td className="py-2 pr-3">
            <Badge tone={statusTone(l.status)}>{l.status}</Badge>
          </td>
          <td className="py-2 pr-3">{l.records_fetched}</td>
          <td className="py-2 pr-3">{l.records_inserted}</td>
          <td className="py-2 pr-3">{l.records_updated}</td>
          <td className="py-2 pr-3">{l.records_rejected}</td>
          <td className="max-w-xs py-2 text-xs text-ink-muted">
            {l.error_message ??
              Object.entries((l.details?.rejection_reasons as Record<string, number>) ?? {})
                .map(([k, v]) => `${k}: ${v}`)
                .join('; ')}
          </td>
        </tr>
      ))}
    </Table>
  )
}

function SmsLogs() {
  const { i18n } = useTranslation()
  const [status, setStatus] = useState('')
  const q = useQuery({
    queryKey: ['admin', 'sms', status],
    queryFn: () => endpoints.adminSms(status || undefined),
  })
  return (
    <div className="space-y-4">
      <div className="w-56">
        <Select
          aria-label="Delivery status"
          value={status}
          onChange={(e) => setStatus(e.target.value)}
        >
          <option value="">All statuses</option>
          {['queued', 'sent', 'delivered', 'failed', 'rejected', 'received'].map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </Select>
      </div>
      {!q.data ? (
        <Skeleton className="h-64" />
      ) : !q.data.length ? (
        <EmptyState>No SMS yet.</EmptyState>
      ) : (
        <Table
          head={['Time', 'Phone', 'Direction', 'Type', 'Message', 'Encoding', 'Status', 'Retries']}
        >
          {q.data.map((l) => (
            <tr key={l.id} className="border-b border-rule align-top">
              <td className="py-2 pr-3 whitespace-nowrap">
                {dateTime(l.created_at, i18n.language)}
              </td>
              <td className="py-2 pr-3">{l.phone_number_masked}</td>
              <td className="py-2 pr-3">{l.direction}</td>
              <td className="py-2 pr-3">{l.message_type}</td>
              <td className="max-w-sm py-2 pr-3 whitespace-pre-line">{l.message}</td>
              <td className="py-2 pr-3">
                {l.encoding} × {l.segments}
              </td>
              <td className="py-2 pr-3">
                <Badge tone={statusTone(l.delivery_status)}>{l.delivery_status}</Badge>
                {l.error_message && (
                  <span className="block text-xs text-alert">{l.error_message}</span>
                )}
              </td>
              <td className="py-2">{l.retry_count}</td>
            </tr>
          ))}
        </Table>
      )}
    </div>
  )
}

function Reports() {
  const { i18n } = useTranslation()
  const qc = useQueryClient()
  const [status, setStatus] = useState('pending')
  const q = useQuery({
    queryKey: ['admin', 'reports', status],
    queryFn: () => endpoints.adminReports(status),
  })
  const review = useMutation({
    mutationFn: ({ id, s }: { id: number; s: string }) => endpoints.reviewReport(id, s),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['admin'] }),
  })
  return (
    <div className="space-y-4">
      <Notice tone="info">
        Reports are anonymous and never name a trader. A low offer can have legitimate reasons
        (quality, grade, transport).
      </Notice>
      <div className="w-56">
        <Select
          aria-label="Review status"
          value={status}
          onChange={(e) => setStatus(e.target.value)}
        >
          {['pending', 'reviewed', 'dismissed', 'actioned'].map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </Select>
      </div>
      {!q.data ? (
        <Skeleton className="h-40" />
      ) : !q.data.length ? (
        <EmptyState>No {status} reports.</EmptyState>
      ) : (
        <ul className="divide-y divide-rule border-y border-rule">
          {q.data.map((r) => (
            <li key={r.id} className="grid gap-2 py-4 md:grid-cols-[1fr_auto] md:items-center">
              <div>
                <p className="font-semibold">
                  {r.commodity_name} at {r.market_name}
                </p>
                <p className="text-sm figures">
                  Offered ₹{r.offered_price}/kg · reference{' '}
                  {r.reference_price ? `₹${r.reference_price}/kg` : 'none'} ·{' '}
                  {dateTime(r.created_at, i18n.language)}
                </p>
                {r.description && <p className="mt-1 text-sm text-ink-muted">{r.description}</p>}
              </div>
              {status === 'pending' && (
                <div className="flex gap-2">
                  {['reviewed', 'actioned', 'dismissed'].map((s) => (
                    <Button
                      key={s}
                      size="sm"
                      variant={s === 'dismissed' ? 'ghost' : 'outline'}
                      onClick={() => review.mutate({ id: r.id, s })}
                    >
                      {s}
                    </Button>
                  ))}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function Farmers() {
  const { i18n } = useTranslation()
  const q = useQuery({ queryKey: ['admin', 'farmers'], queryFn: () => endpoints.adminFarmers() })
  if (!q.data) return <Skeleton className="h-40" />
  if (!q.data.items.length) return <EmptyState>No farmers registered yet.</EmptyState>
  return (
    <Table
      head={[
        'Name',
        'Phone',
        'District',
        'Language',
        'Verified',
        'SMS',
        'Crops followed',
        'Joined',
      ]}
    >
      {q.data.items.map((f) => (
        <tr key={f.id} className="border-b border-rule">
          <td className="py-2 pr-3">{f.full_name ?? '—'}</td>
          <td className="py-2 pr-3">{f.phone_number_masked}</td>
          <td className="py-2 pr-3">{f.district_name ?? '—'}</td>
          <td className="py-2 pr-3">{f.preferred_language ?? '—'}</td>
          <td className="py-2 pr-3">{f.is_verified ? 'yes' : 'no'}</td>
          <td className="py-2 pr-3">{f.sms_enabled ? 'on' : 'off'}</td>
          <td className="py-2 pr-3">{f.subscriptions}</td>
          <td className="py-2">{dateTime(f.created_at, i18n.language)}</td>
        </tr>
      ))}
    </Table>
  )
}

function Health() {
  const q = useQuery({ queryKey: ['admin', 'health'], queryFn: endpoints.systemHealth })
  const h = q.data
  if (!h) return <Skeleton className="h-40" />
  const rows: [string, string, boolean][] = [
    ['Database', h.database.detail, h.database.ok],
    [
      'Latest official price',
      h.data_freshness.latest_official_price_date
        ? `${h.data_freshness.latest_official_price_date} (${h.data_freshness.age_days} days old)`
        : 'None yet',
      !h.data_freshness.is_stale,
    ],
    [
      'Ingestion failures (24h)',
      String(h.ingestion_failures_last_24h),
      h.ingestion_failures_last_24h === 0,
    ],
    [
      'data.gov.in API key',
      h.government_api_key_configured ? 'Configured' : 'Not configured',
      h.government_api_key_configured,
    ],
    ['SMS', `${h.sms.provider}, sending ${h.sms.sending_enabled ? 'ON' : 'off (mock)'}`, true],
    ['Environment', `${h.environment} v${h.version}`, true],
  ]
  return (
    <dl className="divide-y divide-rule border-y border-rule">
      {rows.map(([k, v, ok]) => (
        <div key={k} className="grid grid-cols-[auto_1fr] gap-4 py-3 sm:grid-cols-[16rem_1fr]">
          <dt className="font-semibold">
            <span
              aria-hidden
              className={cn('mr-2 inline-block size-2.5 rounded-full', ok ? 'bg-leaf' : 'bg-alert')}
            />
            {k}
          </dt>
          <dd>{v}</dd>
        </div>
      ))}
    </dl>
  )
}

export default function AdminDashboard() {
  const { t } = useTranslation()
  const tabs = [
    ['overview', t('admin.overview'), <Overview key="o" />],
    ['ingestion', t('admin.ingestion'), <Ingestion key="i" />],
    ['sms', t('admin.sms'), <SmsLogs key="s" />],
    ['reports', t('admin.reports'), <Reports key="r" />],
    ['farmers', t('admin.farmers'), <Farmers key="f" />],
    ['health', t('admin.health'), <Health key="h" />],
  ] as const
  return (
    <Page>
      <PageHeader title={t('admin.title')} />
      <Tabs defaultValue="overview">
        <TabsList className="mb-6">
          {tabs.map(([v, label]) => (
            <TabsTrigger key={v} value={v}>
              {label}
            </TabsTrigger>
          ))}
        </TabsList>
        {tabs.map(([v, , node]) => (
          <TabsContent key={v} value={v}>
            {node}
          </TabsContent>
        ))}
      </Tabs>
    </Page>
  )
}
