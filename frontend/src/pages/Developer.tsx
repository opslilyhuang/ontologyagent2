import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { Code2, Copy, Check, ExternalLink, MessageCircle, Database, FileJson, Cpu } from 'lucide-react'
import { useT } from '@/i18n'
const BASE_PATH = (import.meta.env.BASE_URL || '/').replace(/\/$/, '')
const BASE_URL = typeof window !== 'undefined'
  ? `${window.location.origin}${BASE_PATH}`
  : ''

export function DeveloperPage() {
  const { t } = useT()
  const navigate = useNavigate()
  const [copied, setCopied] = useState(false)
  const [mcpConfigCopied, setMcpConfigCopied] = useState(false)
  const [mcpConfig, setMcpConfig] = useState<string>('')

  useEffect(() => {
    if (typeof window === 'undefined') return
    const base = `${window.location.origin}${(import.meta.env.BASE_URL || '/').replace(/\/$/, '')}`
    const sseUrl = `${base}/api/v1/mcp/sse`
    const cfg = JSON.stringify({
      mcpServers: {
        'ontology-agent': {
          url: sseUrl,
          transport: 'streamable-http',
        },
      },
    }, null, 2)
    setMcpConfig(cfg)
  }, [])

  const copyBaseUrl = () => {
    if (!BASE_URL) return
    navigator.clipboard.writeText(BASE_URL).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    })
  }

  const copyMcpConfig = () => {
    if (!mcpConfig) return
    navigator.clipboard.writeText(mcpConfig).then(() => {
      setMcpConfigCopied(true)
      setTimeout(() => setMcpConfigCopied(false), 2000)
    })
  }

  return (
    <div className="p-8 fade-in">
      <div className="max-w-4xl mx-auto">
        <div className="mb-8">
          <h1 className="text-2xl font-bold text-slate-800 flex items-center gap-2">
            <Code2 size={28} className="text-indigo-500" />
            {t('developer.title')}
          </h1>
          <p className="text-slate-500 text-sm mt-1">{t('developer.subtitle')}</p>
        </div>

        {/* Base URL */}
        <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-5 mb-6">
          <h2 className="text-sm font-semibold text-slate-700 mb-1">{t('developer.baseurl')}</h2>
          <p className="text-xs text-slate-500 mb-3">{t('developer.baseurl.hint')}</p>
          <div className="flex items-center gap-2">
            <code className="flex-1 px-4 py-2.5 bg-slate-50 rounded-xl text-sm text-slate-800 border border-slate-100 truncate">
              {BASE_URL || '(当前页面)'}
            </code>
            <button
              onClick={copyBaseUrl}
              className="flex items-center gap-2 px-4 py-2.5 bg-indigo-50 text-indigo-700 rounded-xl text-sm font-medium hover:bg-indigo-100 transition"
            >
              {copied ? <Check size={16} /> : <Copy size={16} />}
              {copied ? t('developer.copied') : t('developer.copy')}
            </button>
          </div>
        </div>

        {/* 数据 API */}
        <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-5 mb-6">
          <h2 className="text-sm font-semibold text-slate-700 flex items-center gap-2 mb-1">
            <Database size={18} className="text-violet-500" />
            {t('developer.dataapi')}
          </h2>
          <p className="text-xs text-slate-500 mb-4">{t('developer.dataapi.desc')}</p>
          <p className="text-xs font-medium text-slate-600 mb-2">{t('developer.dataapi.endpoints')}</p>
          <ul className="space-y-1.5 text-sm text-slate-700">
            <li><code className="px-1.5 py-0.5 bg-slate-100 rounded">GET /api/v1/ontologies/{'{id}'}/entities</code> — 查询实体（可 ?class_name= 过滤）</li>
            <li><code className="px-1.5 py-0.5 bg-slate-100 rounded">POST /api/v1/ontologies/{'{id}'}/search</code> — 语义检索</li>
            <li><code className="px-1.5 py-0.5 bg-slate-100 rounded">POST /api/v1/ontologies/{'{id}'}/graph-query</code> — Cypher 图谱查询</li>
            <li><code className="px-1.5 py-0.5 bg-slate-100 rounded">GET /api/v1/ontologies/{'{id}'}/graph</code> — 图拓扑数据</li>
          </ul>
          <p className="text-xs text-slate-500 mt-3">本体 ID 在「本体管理」进入对应本体详情后可从 URL 或接口中获取。</p>
        </div>

        {/* 问答 API / 嵌入 */}
        <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-5 mb-6">
          <h2 className="text-sm font-semibold text-slate-700 flex items-center gap-2 mb-1">
            <MessageCircle size={18} className="text-emerald-500" />
            {t('developer.qaapi')}
          </h2>
          <p className="text-xs text-slate-500 mb-4">{t('developer.qaapi.desc')}</p>
          <ul className="space-y-2 text-sm text-slate-700">
            <li>
              <strong>Chat 接口</strong>：<code className="px-1.5 py-0.5 bg-slate-100 rounded">POST /api/v1/qa/sessions/{'{session_id}'}/chat</code>
              <br />
              <span className="text-xs text-slate-500">Body: {`{ "question": "...", "history": [] }`}，Header: <code>X-Api-Key: &lt;会话 API Key&gt;</code></span>
            </li>
            <li>
              <strong>嵌入</strong>：在「智能问答」中创建会话后，复制「Embed URL」在第三方页面用 iframe 嵌入即可。
            </li>
          </ul>
          <button
            onClick={() => navigate('/qa')}
            className="mt-3 flex items-center gap-2 text-sm text-indigo-600 hover:text-indigo-700 font-medium"
          >
            <ExternalLink size={14} />
            前往智能问答创建会话并获取 API Key
          </button>
        </div>

        {/* API Key */}
        <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-5 mb-6">
          <h2 className="text-sm font-semibold text-slate-700 mb-1">{t('developer.apikey')}</h2>
          <p className="text-xs text-slate-500">{t('developer.apikey.desc')}</p>
        </div>

        {/* OpenAPI 闭环 */}
        <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-5 mb-6">
          <h2 className="text-sm font-semibold text-slate-700 flex items-center gap-2 mb-1">
            <FileJson size={18} className="text-amber-500" />
            {t('developer.openapi')}
          </h2>
          <p className="text-xs text-slate-500 mb-3">{t('developer.openapi.desc')}</p>
          <button
            onClick={() => navigate('/ontologies')}
            className="flex items-center gap-2 text-sm text-indigo-600 hover:text-indigo-700 font-medium"
          >
            <ExternalLink size={14} />
            {t('developer.openapi.goto')}
          </button>
        </div>

        {/* MCP 模式 */}
        <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-5 mb-6">
          <h2 className="text-sm font-semibold text-slate-700 flex items-center gap-2 mb-1">
            <Cpu size={18} className="text-sky-500" />
            {t('developer.mcp')}
          </h2>
          <p className="text-xs text-slate-500 mb-3">{t('developer.mcp.desc')}</p>
          <p className="text-xs font-medium text-slate-600 mb-2">{t('developer.mcp.url')}</p>
          <code className="block text-xs text-slate-600 bg-slate-50 rounded-lg px-3 py-2 mb-3 break-all">
            {typeof window !== 'undefined' ? `${window.location.origin}${(import.meta.env.BASE_URL || '/').replace(/\/$/, '')}/api/v1/mcp/sse` : '/api/v1/mcp/sse'}
          </code>
          <p className="text-xs font-medium text-slate-600 mb-2">{t('developer.mcp.cursor')}</p>
          <div className="relative">
            <pre className="text-xs font-mono bg-slate-900 text-slate-300 rounded-xl p-4 overflow-x-auto whitespace-pre">
              {mcpConfig || '{}'}
            </pre>
            <button
              onClick={copyMcpConfig}
              className="absolute top-2 right-2 flex items-center gap-1 px-2 py-1 rounded-lg bg-slate-700 text-slate-200 hover:bg-slate-600 text-xs"
            >
              {mcpConfigCopied ? <Check size={12} /> : <Copy size={12} />}
              {mcpConfigCopied ? t('developer.copied') : t('developer.copy')}
            </button>
          </div>
          <p className="text-xs text-slate-500 mt-3">
            在 Cursor 设置中配置 MCP 后，可将本平台「列出本体、查询实体、语义检索、智能问答」作为 AI 工具使用。
          </p>
        </div>

        {/* 示例 */}
        <div className="bg-slate-900 rounded-2xl p-5 text-slate-300">
          <h3 className="text-sm font-semibold text-slate-200 mb-3">{t('developer.example')} — Chat</h3>
          <pre className="text-xs font-mono overflow-x-auto whitespace-pre">
{`curl -X POST "${BASE_URL || 'https://your-host'}/api/v1/qa/sessions/<session_id>/chat" \\
  -H "Content-Type: application/json" \\
  -H "X-Api-Key: <your_api_key>" \\
  -d '{"question":"查询某类实体数量","history":[]}'`}
          </pre>
        </div>
      </div>
    </div>
  )
}
