import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource-variable/bricolage-grotesque'
import '@fontsource-variable/ibm-plex-sans'
import '@fontsource/ibm-plex-mono/400.css'
import '@fontsource/ibm-plex-mono/600.css'
import './index.css'
import App from './App.tsx'
import { LabProvider } from './lib/store.tsx'
import { STATIC } from './api/client'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <LabProvider>
      {STATIC && (
        <div style={{ background: '#1e1b4b', color: 'white', textAlign: 'center', fontSize: 13, padding: '6px 12px' }}>
          Live demo: read-only snapshot of a real AgentRank Lab run (local model, fictional Lab sites). Run the repo locally for live audits.
        </div>
      )}
      <App />
    </LabProvider>
  </StrictMode>,
)
