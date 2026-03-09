/**
 * 在浏览器中启动 MSW，拦截 API 请求，用于纯静态演示（如 GitHub Pages）。
 */
export async function initDemoMock(): Promise<void> {
  const { setupWorker } = await import('msw/browser')
  const { demoHandlers } = await import('./demoHandlers')
  const worker = setupWorker(...demoHandlers)
  await worker.start({
    onUnhandledRequest: 'bypass',
    quiet: true,
    serviceWorker: { url: (import.meta.env.BASE_URL || '/') + 'mockServiceWorker.js' },
  })
}
