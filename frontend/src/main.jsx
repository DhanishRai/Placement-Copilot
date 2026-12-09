import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import '@fontsource/anton/latin-400.css'
import '@fontsource-variable/dm-sans'
import './styles/foundation.css'
import FoundationPage from './pages/FoundationPage'

createRoot(document.getElementById('root')).render(<StrictMode><FoundationPage /></StrictMode>)
