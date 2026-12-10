import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'

export function HomePage() {
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h1 className="text-2xl font-semibold">No-surprises claims</h1>
        </CardTitle>
        <CardDescription>Rules decide. AI explains. Humans stay in the loop.</CardDescription>
      </CardHeader>
      <CardContent>
        <p className="text-sm text-muted-foreground">Customer and adjuster screens are coming soon.</p>
      </CardContent>
    </Card>
  )
}
