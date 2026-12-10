import { CheckCircle2, Circle } from 'lucide-react'
import { toast } from 'sonner'

import { useUploadDocument } from '@/api/hooks'
import type { ClaimCustomerView, DocType, DocumentOut } from '@/api/types'
import { ExtractedFields } from '@/components/ExtractedFields'
import { FileDropzone } from '@/components/FileDropzone'
import { latestOfType } from '@/lib/documents'
import { DOC_LABELS } from '@/lib/labels'

function Slot({ claimId, type, document }: { claimId: number; type: DocType; document?: DocumentOut }) {
  const upload = useUploadDocument(claimId)
  const label = DOC_LABELS[type]
  return (
    <li className="space-y-3 rounded-xl border bg-card p-4">
      <p className="flex items-center gap-2 text-sm font-semibold">
        {document ? (
          <CheckCircle2 className="size-4 text-success" aria-label="Uploaded" />
        ) : (
          <Circle className="size-4 text-muted-foreground" aria-label="Not uploaded yet" />
        )}
        {label}
      </p>
      {document && (
        <div aria-live="polite">
          <p className="mb-1 text-xs break-all text-muted-foreground">{document.original_filename}</p>
          <ExtractedFields document={document} />
        </div>
      )}
      <FileDropzone
        label={document ? `Replace ${label.toLowerCase()}` : `Upload ${label.toLowerCase()}`}
        busy={upload.isPending}
        onFile={(file) =>
          upload.mutate({ docType: type, file }, { onSuccess: () => toast.success(`${label} uploaded`) })
        }
      />
    </li>
  )
}

export function DocumentUploads({ claim, types }: { claim: ClaimCustomerView; types: DocType[] }) {
  return (
    <ul className="grid items-start gap-4 md:grid-cols-2">
      {types.map((type) => (
        <Slot key={type} claimId={claim.id} type={type} document={latestOfType(claim.documents, type)} />
      ))}
    </ul>
  )
}
