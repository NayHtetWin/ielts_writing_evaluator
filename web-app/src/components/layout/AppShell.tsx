import { AppBar, Box, Button, Container, Stack, Tab, Tabs, Toolbar, Typography } from '@mui/material'
import type { ReactNode, SyntheticEvent } from 'react'
import { Link as RouterLink } from 'react-router-dom'
import type { ActiveView } from '../../types'

type AppShellProps = {
  activeView: ActiveView
  onViewChange: (view: ActiveView) => void
  onLogout: () => void
  showAdminLink?: boolean
  children: ReactNode
}

type TabValue = 'tasks' | 'records'

const viewToTab = (view: ActiveView): TabValue =>
  view === 'records' ? 'records' : 'tasks'

export function AppShell({
  activeView,
  onViewChange,
  onLogout,
  showAdminLink = false,
  children,
}: AppShellProps) {
  const handleTabChange = (_event: SyntheticEvent, value: TabValue) => {
    if (value === 'records') {
      onViewChange('records')
    } else {
      onViewChange('chooser')
    }
  }

  return (
    <Box component="main" sx={{ pb: 6 }}>
      <AppBar
        position="sticky"
        color="transparent"
        elevation={0}
        sx={{
          backdropFilter: 'blur(12px)',
          borderBottom: '1px solid',
          borderColor: 'divider',
        }}
      >
        <Toolbar
          sx={{
            width: 'min(1200px, calc(100% - clamp(1rem, 2vw, 2rem)))',
            mx: 'auto',
            py: 1,
            minHeight: 74,
            gap: 2,
            flexWrap: 'wrap',
          }}
        >
          <Box sx={{ mr: 'auto' }}>
            <Typography variant="h5" component="h1">
              Writing Evaluation
            </Typography>
            <Typography variant="body2" color="text.secondary">
              IELTS Writing practice with concise AI feedback.
            </Typography>
          </Box>
          <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1} sx={{ width: { xs: '100%', md: 'auto' } }}>
            <Tabs
              value={viewToTab(activeView)}
              onChange={handleTabChange}
              aria-label="App views"
              sx={{
                minHeight: 46,
                '& .MuiTabs-indicator': {
                  height: 3,
                  borderRadius: 99,
                },
              }}
            >
              <Tab label="Tasks" value="tasks" />
              <Tab label="My Records" value="records" />
            </Tabs>
            {showAdminLink ? (
              <Button
                variant="outlined"
                color="inherit"
                component={RouterLink}
                to="/admin"
                sx={{ minWidth: 100 }}
              >
                Admin
              </Button>
            ) : null}
            <Button variant="outlined" color="inherit" onClick={onLogout} sx={{ minWidth: 100 }}>
              Log out
            </Button>
          </Stack>
        </Toolbar>
      </AppBar>

      <Container
        maxWidth={false}
        sx={{
          width: 'min(1200px, calc(100% - clamp(1rem, 2.5vw, 3rem)))',
          mt: 'clamp(1rem, 2vw, 2rem)',
        }}
      >
        {children}
      </Container>
    </Box>
  )
}
