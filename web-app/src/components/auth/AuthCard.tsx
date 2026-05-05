import { Alert, Box, Button, Card, CardContent, Link, Stack, TextField, Typography } from '@mui/material'
import type { FormEvent } from 'react'
import type { AuthMode } from '../../types'

type AuthCardProps = {
  authMode: AuthMode
  authEmail: string
  authPassword: string
  authLoading: boolean
  authMessage: string
  onSubmit: (event: FormEvent<HTMLFormElement>) => void
  onEmailChange: (value: string) => void
  onPasswordChange: (value: string) => void
  onToggleAuthMode: () => void
}

export function AuthCard({
  authMode,
  authEmail,
  authPassword,
  authLoading,
  authMessage,
  onSubmit,
  onEmailChange,
  onPasswordChange,
  onToggleAuthMode,
}: AuthCardProps) {
  const isLogin = authMode === 'login'

  return (
    <Box
      sx={{
        minHeight: '100vh',
        display: 'grid',
        placeItems: 'center',
        px: 2,
        py: 4,
      }}
    >
      <Card sx={{ width: 'min(560px, 100%)', boxShadow: 4 }}>
        <CardContent sx={{ p: { xs: 3, sm: 4 } }}>
          <Stack component="form" onSubmit={onSubmit} spacing={2.25}>
            <Box>
              <Typography variant="h4" gutterBottom>
                Writing Evaluation
              </Typography>
              <Typography variant="body2" color="text.secondary">
                Sign in to submit IELTS essays and track your progress.
              </Typography>
            </Box>

            <TextField
              label="Email"
              type="email"
              required
              autoComplete="email"
              value={authEmail}
              onChange={(event) => onEmailChange(event.target.value)}
              placeholder="you@example.com"
              fullWidth
            />
            <TextField
              label="Password"
              type="password"
              required
              inputProps={{ minLength: 6 }}
              autoComplete={isLogin ? 'current-password' : 'new-password'}
              value={authPassword}
              onChange={(event) => onPasswordChange(event.target.value)}
              placeholder="Enter password"
              fullWidth
            />

            <Button type="submit" variant="contained" size="large" disabled={authLoading}>
              {authLoading ? 'Please wait...' : isLogin ? 'Sign in' : 'Create account'}
            </Button>

            {authMessage ? (
              <Alert severity={authMessage.toLowerCase().includes('invalid') ? 'error' : 'info'}>
                {authMessage}
              </Alert>
            ) : null}

            <Typography variant="body2" color="text.secondary">
              {isLogin ? 'Need an account?' : 'Already have an account?'}{' '}
              <Link component="button" type="button" underline="hover" onClick={onToggleAuthMode}>
                {isLogin ? 'Register' : 'Sign in'}
              </Link>
            </Typography>
          </Stack>
        </CardContent>
      </Card>
    </Box>
  )
}
