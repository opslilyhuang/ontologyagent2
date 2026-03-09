import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Layers, MessageSquare, Zap, Download, FileText, Loader2 } from 'lucide-react'
import { ontologyApi } from '@/services/api'
import type { Ontology } from '@/types'
import { useT } from '@/i18n'

export function OntologyListSimple() {
  const [ontologies, setOntologies] = useState<Ontology[]>([])
  const [loading, setLoading] = useState(true)
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set())
  const [showPkgModal, setShowPkgModal] = useState(false)
  const [apiSpec, setApiSpec] = useState<Record<string, unknown> | null>(null)
  const [downloading, setDownloading] = useState(false)
  const navigate = useNavigate()
  const { t } = useT()

  useEffect(() => {
    ontologyApi.list()
      .then(data => {
        setOntologies(data)
        setLoading(false)
      })
      .catch(err => {
        console.error('加载本体失败:', err)
        setLoading(false)
      })
  }, [])

  const toggleSelect = (id: string, e?: React.MouseEvent) => {
    e?.stopPropagation()
    setSelectedIds(prev => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }
  const allSelected = ontologies.length > 0 && selectedIds.size === ontologies.length
  const selectAll = (e: React.MouseEvent) => { e.stopPropagation(); setSelectedIds(new Set(ontologies.map(o => o.id))) }
  const clearAll = (e: React.MouseEvent) => { e.stopPropagation(); setSelectedIds(new Set()) }

  const openPackageModal = async (e: React.MouseEvent) => {
    e.stopPropagation()
    if (selectedIds.size === 0) return
    setShowPkgModal(true)
    setApiSpec(null)
    try {
      const res = await ontologyApi.getPackageSpec(Array.from(selectedIds))
      setApiSpec(res.spec)
    } catch { /* ignore */ }
  }

  const handleDownloadSpec = () => {
    if (!apiSpec) return
    const blob = new Blob([JSON.stringify(apiSpec, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'openapi_spec.json'
    a.click()
    URL.revokeObjectURL(url)
  }

  const handleDownloadZip = async () => {
    if (selectedIds.size === 0) return
    setDownloading(true)
    try {
      await ontologyApi.downloadPackage(Array.from(selectedIds))
    } catch (err) {
      alert((err as Error).message)
    } finally {
      setDownloading(false)
    }
  }

  if (loading) {
    return (
      <div className="p-8">
        <div className="max-w-4xl mx-auto">
          <h1 className="text-2xl font-bold text-slate-800 mb-6">本体管理</h1>
          <p className="text-slate-500">加载中...</p>
        </div>
      </div>
    )
  }

  return (
    <div className="p-8 fade-in">
      <div className="max-w-4xl mx-auto">
        {/* Header */}
        <div className="flex flex-wrap items-center justify-between gap-4 mb-6">
          <div>
            <h1 className="text-2xl font-bold text-slate-800">{t('ontologyList.title')}</h1>
            <p className="text-slate-400 text-sm mt-1">{t('ontologyList.title.sub')}</p>
          </div>
          {ontologies.length > 0 && (
            <div className="flex items-center gap-3">
              <button
                onClick={allSelected ? clearAll : selectAll}
                className="text-xs font-medium text-indigo-600 hover:text-indigo-800 transition"
              >
                {allSelected ? t('ontologyList.unselectall') : t('ontologyList.selectall')}
              </button>
              {selectedIds.size > 0 && (
                <>
                  <span className="text-xs text-slate-400">{t('ontologyList.selected', { n: selectedIds.size })}</span>
                  <button
                    onClick={openPackageModal}
                    className="flex items-center gap-1.5 text-xs font-semibold text-white bg-emerald-600 hover:bg-emerald-700 px-3.5 py-1.5 rounded-lg transition"
                  >
                    <Download size={13} /> {t('ontologyList.pack')}
                  </button>
                </>
              )}
            </div>
          )}
        </div>

        {/* 本体列表 */}
        {ontologies.length === 0 ? (
          <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-16 text-center">
            <div className="w-14 h-14 bg-slate-100 rounded-2xl flex items-center justify-center mx-auto mb-4">
              <Layers size={24} className="text-slate-300" />
            </div>
            <p className="text-sm font-medium text-slate-600">暂无本体</p>
            <p className="text-xs text-slate-400 mt-1">先在「数据接入」页上传数据并触发分析</p>
          </div>
        ) : (
          <div className="space-y-3">
            <p className="text-sm text-slate-500 mb-4">共 {ontologies.length} 个本体</p>

            {ontologies.map(o => (
              <div
                key={o.id}
                className="bg-white rounded-2xl border border-slate-100 hover:shadow-md shadow-sm transition-all p-5 flex items-start gap-4 cursor-pointer"
                onClick={() => navigate(`/ontologies/${o.id}`)}
              >
                {/* 勾选 */}
                <div className="flex-shrink-0 pt-0.5" onClick={e => toggleSelect(o.id, e)}>
                  <input
                    type="checkbox"
                    checked={selectedIds.has(o.id)}
                    onChange={() => toggleSelect(o.id)}
                    onClick={e => e.stopPropagation()}
                    className="w-4 h-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-200 cursor-pointer"
                  />
                </div>
                {/* Icon */}
                <div
                  className="w-11 h-11 rounded-xl flex items-center justify-center flex-shrink-0"
                  style={{ background: 'linear-gradient(135deg, #e0e7ff, #ede9fe)' }}
                >
                  <Layers size={18} className="text-indigo-500" />
                </div>

                {/* Info */}
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <p className="text-sm font-semibold text-slate-800">{o.name}</p>
                    {/* Auto 标签 */}
                    {o.batch_id && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs font-medium bg-blue-50 text-blue-700 border border-blue-200">
                        <Zap size={10} />
                        {t('automodeling.auto.tag')}
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-400 mt-0.5">{o.description || '无描述'}</p>
                  <div className="flex items-center gap-2 mt-2">
                    <span className="text-xs text-slate-400">{o.classes.length} 类</span>
                    <span className="text-slate-200">·</span>
                    <span className="text-xs text-slate-400">{o.relations.length} 关系</span>
                    <span className="text-slate-200">·</span>
                    <span className="text-xs text-slate-400">{o.instances_count} 实例</span>
                  </div>
                </div>

                {/* Status */}
                <div className="flex items-center gap-2 flex-shrink-0">
                  <span className={`text-xs font-medium px-2.5 py-0.5 rounded-full ${
                    o.status === 'published' ? 'bg-emerald-50 text-emerald-600' :
                    o.status === 'pending'   ? 'bg-amber-50  text-amber-600'   :
                                               'bg-slate-100 text-slate-500'
                  }`}>
                    {o.status}
                  </span>

                  {o.status === 'published' && (
                    <button
                      onClick={e => {
                        e.stopPropagation()
                        navigate(`/ontologies/${o.id}/chat`)
                      }}
                      className="flex items-center gap-1 text-xs font-medium text-indigo-600 bg-indigo-50 hover:bg-indigo-100 px-2.5 py-1 rounded-lg transition"
                    >
                      <MessageSquare size={11} /> 问答
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}

        {/* 打包导出 Modal */}
        {showPkgModal && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
            <div className="bg-white rounded-2xl shadow-xl w-full max-w-lg overflow-hidden">
              <div className="px-6 pt-6 pb-4 border-b border-slate-100 flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-9 h-9 bg-emerald-50 rounded-xl flex items-center justify-center">
                    <Download size={17} className="text-emerald-600" />
                  </div>
                  <div>
                    <p className="text-sm font-semibold text-slate-800">{t('ontologyList.modal.title')}</p>
                    <p className="text-xs text-slate-400">{t('ontologyList.modal.sub', { n: selectedIds.size })}</p>
                  </div>
                </div>
                <button onClick={() => setShowPkgModal(false)} className="text-slate-400 hover:text-slate-600 transition text-lg leading-none">×</button>
              </div>
              <div className="p-6 space-y-4">
                <div>
                  <p className="text-xs font-medium text-slate-500 mb-2">{t('ontologyList.modal.include')}</p>
                  <div className="flex flex-wrap gap-1.5">
                    {ontologies.filter(o => selectedIds.has(o.id)).map(o => (
                      <span key={o.id} className="text-xs bg-slate-50 border border-slate-100 px-2.5 py-1 rounded-lg flex items-center gap-1.5">
                        <FileText size={11} className="text-slate-400" /> {o.name}
                      </span>
                    ))}
                  </div>
                </div>
                <div className="border border-slate-100 rounded-xl p-4">
                  <div className="flex items-center justify-between mb-2">
                    <div>
                      <p className="text-sm font-semibold text-slate-700">{t('ontologyList.modal.api')}</p>
                      <p className="text-xs text-slate-400">{t('ontologyList.modal.api.sub')}</p>
                    </div>
                    <button onClick={handleDownloadSpec} disabled={!apiSpec}
                      className="text-xs font-semibold text-indigo-600 bg-indigo-50 hover:bg-indigo-100 disabled:opacity-40 px-3 py-1.5 rounded-lg flex items-center gap-1 transition">
                      <Download size={11} /> {t('ontologyList.modal.dlJson')}
                    </button>
                  </div>
                  {apiSpec && (
                    <div className="mt-2 bg-slate-50 rounded-lg p-3 max-h-32 overflow-y-auto">
                      <code className="text-[10px] text-slate-500 whitespace-pre-wrap font-mono">
                        {JSON.stringify(apiSpec, null, 2).slice(0, 600)}{JSON.stringify(apiSpec, null, 2).length > 600 ? '\n…' : ''}
                      </code>
                    </div>
                  )}
                </div>
                <div className="border border-slate-100 rounded-xl p-4 flex items-center justify-between">
                  <div>
                    <p className="text-sm font-semibold text-slate-700">{t('ontologyList.modal.pkg')}</p>
                    <p className="text-xs text-slate-400">{t('ontologyList.modal.pkg.sub')}</p>
                  </div>
                  <button onClick={handleDownloadZip} disabled={downloading}
                    className="text-xs font-semibold text-emerald-600 bg-emerald-50 hover:bg-emerald-100 disabled:opacity-40 px-3 py-1.5 rounded-lg flex items-center gap-1 transition">
                    {downloading ? <><Loader2 size={11} className="animate-spin" /> {t('ontologyList.downloading')}</> : <><Download size={11} /> {t('ontologyList.modal.dlZip')}</>}
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
