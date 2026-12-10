import { zodResolver } from '@hookform/resolvers/zod'
import { ShieldCheck } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { Navigate, useNavigate } from 'react-router-dom'
import { toast } from 'sonner'
import { z } from 'zod'

import { Field } from '@/components/Field'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { fieldAria } from '@/lib/aria'

import { homePath, useAuth } from './context'

const schema = z.object({
  email: z.email('Enter a valid email address.'),
  password: z.string().min(1, 'Enter your password.'),
})

const DEMO = {
  Customer: 'priya@demo.in',
  Adjuster: 'arjun@demo.in',
}

const POINTS = [
  'See your expected payout before you file',
  'Every deduction explained, with what would change it',
  'Rules decide, AI explains, people stay in charge',
]

export function LoginPage() {
  const { user, login } = useAuth()
  const navigate = useNavigate()
  const {
    register,
    handleSubmit,
    setValue,
    setError,
    formState: { errors, isSubmitting },
  } = useForm({ resolver: zodResolver(schema), mode: 'onTouched', defaultValues: { email: '', password: '' } })

  if (user) return <Navigate to={homePath(user.role)} replace />

  const submit = handleSubmit(async ({ email, password }) => {
    try {
      const signedIn = await login(email, password)
      toast.success(`Welcome, ${signedIn.name}`)
      void navigate(homePath(signedIn.role), { replace: true })
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Could not sign you in.'
      setError('root', { message })
      toast.error(message)
    }
  })

  return (
    <main className="grid min-h-screen lg:grid-cols-2">
      <section className="flex flex-col justify-center gap-6 bg-indigo-600 p-8 text-white lg:p-16">
        <p className="flex items-center gap-2 text-xl font-semibold">
          <ShieldCheck aria-hidden="true" /> ClaimClear
        </p>
        <h1 className="text-3xl font-semibold">Motor claims with no surprises.</h1>
        <ul className="space-y-2 text-sm text-indigo-100">
          {POINTS.map((point) => (
            <li key={point}>• {point}</li>
          ))}
        </ul>
      </section>
      <section className="flex items-center justify-center p-6">
        <div className="w-full max-w-sm space-y-6">
          <div>
            <h2 className="text-2xl font-semibold">Sign in</h2>
            <p className="text-sm text-muted-foreground">Use your account, or try a demo one.</p>
          </div>
          <form onSubmit={submit} noValidate className="space-y-4">
            <Field id="email" label="Email" error={errors.email?.message}>
              <Input
                id="email"
                type="email"
                autoComplete="username"
                {...fieldAria('email', errors.email?.message)}
                {...register('email')}
              />
            </Field>
            <Field id="password" label="Password" error={errors.password?.message}>
              <Input
                id="password"
                type="password"
                autoComplete="current-password"
                {...fieldAria('password', errors.password?.message)}
                {...register('password')}
              />
            </Field>
            {errors.root && (
              <p role="alert" className="text-sm text-destructive">
                {errors.root.message}
              </p>
            )}
            <Button type="submit" className="w-full" disabled={isSubmitting}>
              {isSubmitting ? 'Signing in…' : 'Sign in'}
            </Button>
          </form>
          <div className="grid grid-cols-2 gap-3">
            {Object.entries(DEMO).map(([role, email]) => (
              <Button
                key={role}
                variant="outline"
                onClick={() => {
                  setValue('email', email, { shouldValidate: true })
                  setValue('password', 'Demo@1234', { shouldValidate: true })
                }}
              >
                Try demo: {role}
              </Button>
            ))}
          </div>
        </div>
      </section>
    </main>
  )
}
