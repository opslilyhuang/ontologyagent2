import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import './index.css'
import { LangProvider } from '@/i18n'
import { App } from '@/App'

// 与 vite base 一致，云服务器通过 http://ip/ontologyagent 访问
const basename = (import.meta.env.BASE_URL || '/').replace(/\/$/, '') || undefined

async function bootstrap() {
  // 演示模式（GitHub Pages 等纯静态部署）：在浏览器内拦截 API，无需后端
  if (import.meta.env.VITE_DEMO_MODE === 'true') {
    const { initDemoMock } = await import('@/mocks/initDemo')
    await initDemoMock()
  }

  createRoot(document.getElementById('root')!).render(
    <StrictMode>
      <BrowserRouter basename={basename} future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <LangProvider>
          <App />
        </LangProvider>
      </BrowserRouter>
    </StrictMode>
  )
}

bootstrap()
