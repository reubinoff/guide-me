import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { registerSW } from 'virtual:pwa-register'
import { AuthProvider } from './contexts/AuthContext'
import './i18n' // Initialize i18n before app
import './index.css'
import App from './App.tsx'

// Register service worker for PWA
registerSW({
  onNeedRefresh() {
    // Optional: show a prompt to reload when new content is available
    console.log('New content available, refresh to update.')
  },
  onOfflineReady() {
    console.log('App ready to work offline')
  },
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <App />
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>,
)
