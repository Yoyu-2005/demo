import { Loader2, Upload } from 'lucide-react'
import { useId, useState } from 'react'

import { cn } from '@/lib/utils'

const ACCEPT = ['application/pdf', 'image/jpeg', 'image/png']
const MAX_BYTES = 10 * 1024 * 1024

export function FileDropzone({
  label,
  busy,
  onFile,
}: {
  label: string
  busy?: boolean
  onFile: (file: File) => void
}) {
  const id = useId()
  const [over, setOver] = useState(false)
  const [error, setError] = useState('')

  const pick = (file: File | undefined) => {
    if (!file || busy) return
    if (!ACCEPT.includes(file.type)) return setError('Please choose a PDF, JPG or PNG file.')
    if (file.size > MAX_BYTES) return setError('That file is over 10 MB.')
    setError('')
    onFile(file)
  }

  return (
    <div>
      <label
        htmlFor={id}
        onDragOver={(event) => {
          event.preventDefault()
          setOver(true)
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(event) => {
          event.preventDefault()
          setOver(false)
          pick(event.dataTransfer.files[0])
        }}
        className={cn(
          'flex cursor-pointer flex-col items-center gap-1 rounded-xl border-2 border-dashed p-5 text-center focus-within:ring-2 focus-within:ring-ring',
          over && 'border-primary bg-indigo-50',
        )}
      >
        {busy ? (
          <Loader2 className="size-5 animate-spin text-primary" aria-hidden="true" />
        ) : (
          <Upload className="size-5 text-muted-foreground" aria-hidden="true" />
        )}
        <span className="text-sm font-medium">{busy ? 'Uploading…' : label}</span>
        <span className="text-xs text-muted-foreground">Drag and drop or browse · PDF, JPG, PNG up to 10 MB</span>
        <input
          id={id}
          type="file"
          accept={ACCEPT.join(',')}
          disabled={busy}
          className="sr-only"
          onChange={(event) => {
            pick(event.target.files?.[0])
            event.target.value = ''
          }}
        />
      </label>
      {error && (
        <p role="alert" className="mt-1 text-xs text-destructive">
          {error}
        </p>
      )}
    </div>
  )
}
