import { useQuery } from '@tanstack/react-query'
import { useEffect, useState } from 'react'

import { api } from '@/api/client'
import type { DocumentOut } from '@/api/types'
import { ErrorState } from '@/components/ErrorState'
import { Skeleton } from '@/components/ui/skeleton'

/** Documents need the auth header, so they are fetched and shown from an object URL. */
export function DocumentViewer({ document }: { document: DocumentOut }) {
  const file = useQuery({
    queryKey: ['file', document.id],
    queryFn: () => api.blob(`/documents/${document.id}/file`),
    staleTime: Infinity,
  })
  const [url, setUrl] = useState<string | null>(null)

  useEffect(() => {
    if (!file.data) return
    const next = URL.createObjectURL(file.data)
    // eslint-disable-next-line react-hooks/set-state-in-effect -- the URL must be revoked with the effect
    setUrl(next)
    return () => URL.revokeObjectURL(next)
  }, [file.data])

  if (file.isError) return <ErrorState message={file.error.message} onRetry={() => void file.refetch()} />
  if (!url) return <Skeleton className="h-[28rem] w-full" />
  if (document.mime_type.startsWith('image/')) {
    return <img src={url} alt={document.original_filename} className="w-full rounded-lg border" />
  }
  return <iframe src={`${url}#toolbar=0&view=FitH`} title={document.original_filename} className="h-[28rem] w-full rounded-lg border" />
}
