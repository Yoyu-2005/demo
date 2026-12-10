import { useSubmitClaim } from '@/api/hooks'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from '@/components/ui/alert-dialog'
import { Button } from '@/components/ui/button'

export function SubmitButton({
  claimId,
  label,
  disabled,
}: {
  claimId: number
  label: string
  disabled?: boolean
}) {
  const submit = useSubmitClaim(claimId)
  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <Button disabled={disabled || submit.isPending}>{submit.isPending ? 'Submitting…' : label}</Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Submit this claim?</AlertDialogTitle>
          <AlertDialogDescription>
            We will start checking it straight away. You cannot edit it unless we ask for more information.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Not yet</AlertDialogCancel>
          <AlertDialogAction onClick={() => submit.mutate(undefined)}>
            Submit claim
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
