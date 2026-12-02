import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router'
import '@fontsource/atkinson-hyperlegible-next/400.css'
import '@fontsource/atkinson-hyperlegible-next/700.css'
import '@fontsource-variable/martian-mono'
import { ApiError } from './api/errors'
import App from './App.tsx'
import './index.css'

// render's free tier sleeps, so start waking it before anyone signs in
fetch(`${import.meta.env.VITE_API_URL}/health`).catch(() => {})

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      // 4xx won't fix itself, 5xx may be render waking up
      retry: (failures, error) =>
        !(error instanceof ApiError && error.status < 500) && failures < 2,
    },
  },
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
)
