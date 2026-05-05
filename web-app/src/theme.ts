import { createTheme, responsiveFontSizes } from '@mui/material/styles'

let appTheme = createTheme({
  palette: {
    mode: 'light',
    primary: {
      main: '#4b5fc9',
      light: '#dfe3ff',
      dark: '#33429c',
      contrastText: '#ffffff',
    },
    secondary: {
      main: '#5f5b72',
    },
    background: {
      default: '#f7f8ff',
      paper: '#ffffff',
    },
    error: {
      main: '#ba1a1a',
    },
    warning: {
      main: '#9a6700',
    },
    success: {
      main: '#256d1b',
    },
    text: {
      primary: '#1b1b23',
      secondary: '#444656',
    },
  },
  shape: {
    borderRadius: 20,
  },
  spacing: 8,
  typography: {
    fontFamily: '"Roboto Flex", "Roboto", "Segoe UI", Arial, sans-serif',
    h3: {
      fontSize: 'clamp(1.55rem, 1.2rem + 1.2vw, 2.2rem)',
      fontWeight: 650,
      lineHeight: 1.2,
      letterSpacing: '-0.01em',
    },
    h4: {
      fontSize: 'clamp(1.3rem, 1.1rem + 0.8vw, 1.75rem)',
      fontWeight: 620,
      lineHeight: 1.25,
      letterSpacing: '-0.01em',
    },
    h5: {
      fontSize: 'clamp(1.12rem, 1rem + 0.6vw, 1.4rem)',
      fontWeight: 600,
      lineHeight: 1.3,
    },
    h6: {
      fontSize: 'clamp(1rem, 0.95rem + 0.4vw, 1.18rem)',
      fontWeight: 600,
      lineHeight: 1.35,
    },
    body1: {
      fontSize: 'clamp(0.98rem, 0.92rem + 0.16vw, 1.06rem)',
      lineHeight: 1.65,
    },
    body2: {
      fontSize: 'clamp(0.9rem, 0.86rem + 0.14vw, 0.98rem)',
      lineHeight: 1.6,
    },
    button: {
      textTransform: 'none',
      fontWeight: 600,
      letterSpacing: '0.01em',
    },
  },
  components: {
    MuiCssBaseline: {
      styleOverrides: {
        body: {
          minHeight: '100vh',
          background:
            'radial-gradient(circle at top right, #e9ecff 0%, rgba(233, 236, 255, 0) 44%), linear-gradient(180deg, #fbfbff 0%, #f4f6ff 100%)',
        },
      },
    },
    MuiButton: {
      defaultProps: {
        disableElevation: true,
      },
      styleOverrides: {
        root: {
          borderRadius: 14,
          minHeight: 42,
        },
      },
    },
    MuiCard: {
      styleOverrides: {
        root: {
          borderRadius: 24,
        },
      },
    },
    MuiOutlinedInput: {
      styleOverrides: {
        root: {
          borderRadius: 14,
        },
      },
    },
    MuiTab: {
      styleOverrides: {
        root: {
          minHeight: 44,
          fontWeight: 600,
        },
      },
    },
  },
})

appTheme = responsiveFontSizes(appTheme)

export { appTheme }
