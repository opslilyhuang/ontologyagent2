import { useState } from 'react'
import { Check, X, Edit2, Trash2, FileText, Database, Globe } from 'lucide-react'
import { useT } from '@/i18n'
import type { DataSource, DataType } from '@/types'

interface DataSourceTableProps {
  sources: DataSource[]
  selectedIds: Set<string>
  onToggleSelect: (id: string) => void
  onDelete?: (id: string, name: string) => void
  onRename?: (id: string, newName: string) => Promise<void>
  onViewOntology?: (sourceId: string) => void
  groupByType?: boolean
}

const TYPE_ICONS: Record<string, any> = { file: FileText, database: Database, api: Globe }

export function DataSourceTable({
  sources,
  selectedIds,
  onToggleSelect,
  onDelete,
  onRename,
  onViewOntology,
  groupByType = true
}: DataSourceTableProps) {
  const { t } = useT()
  const [editingId, setEditingId] = useState<string | null>(null)
  const [editingName, setEditingName] = useState('')
  const [validationResult, setValidationResult] = useState<{ valid: boolean; message?: string } | null>(null)

  const startEdit = (source: DataSource) => {
    setEditingId(source.id)
    setEditingName(source.name)
    setValidationResult(null)
  }

  const cancelEdit = () => {
    setEditingId(null)
    setEditingName('')
    setValidationResult(null)
  }

  const saveEdit = async (sourceId: string) => {
    if (!onRename) return

    if (!editingName.trim()) {
      setValidationResult({ valid: false, message: '表名不能为空' })
      return
    }

    // 检查重名
    const existing = sources.find(s => s.name === editingName && s.id !== sourceId)
    if (existing) {
      setValidationResult({ valid: false, message: '表名已存在' })
      return
    }

    try {
      await onRename(sourceId, editingName)
      setEditingId(null)
      setValidationResult(null)
    } catch (err) {
      setValidationResult({ valid: false, message: '保存失败' })
    }
  }

  const groupedSources = sources.reduce((acc, source) => {
    const dataType = source.data_type || 'unknown'
    if (!acc[dataType]) {
      acc[dataType] = []
    }
    acc[dataType].push(source)
    return acc
  }, {} as Record<DataType, DataSource[]>)

  const typeLabels: Record<string, string> = {
    structured: t('automodeling.type.structured'),
    unstructured: t('automodeling.type.unstructured'),
    image: t('automodeling.type.image'),
    unknown: '未知类型'
  }

  if (sources.length === 0) {
    return (
      <div className="border border-dashed border-slate-200 rounded-xl p-6 text-center">
        <p className="text-xs text-slate-400">{t('ingest.sources.empty')}</p>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      {Object.entries(groupedSources).map(([dataType, dataSourcesOfType]) => (
        <div key={dataType}>
          {groupByType && (
            <div className="text-xs font-medium text-slate-500 mb-2 px-1">
              {typeLabels[dataType] || dataType} ({dataSourcesOfType.length})
            </div>
          )}
          <div className="space-y-2">
            {dataSourcesOfType.map(source => {
              const Icon = TYPE_ICONS[source.type] || FileText
              const statusBg    = source.status === 'analyzed' ? 'bg-emerald-50'  : source.status === 'error' ? 'bg-red-50'   : 'bg-slate-100'
              const statusColor = source.status === 'analyzed' ? 'text-emerald-600' : source.status === 'error' ? 'text-red-500' : 'text-slate-500'
              const isSelected  = selectedIds.has(source.id)
              const isEditing   = editingId === source.id

              return (
                <div
                  key={source.id}
                  className={`flex items-center gap-3 p-3 rounded-lg border transition ${
                    isSelected ? 'border-indigo-300 bg-indigo-50' : 'border-slate-100 hover:border-slate-200'
                  }`}
                >
                  {/* Checkbox */}
                  <input
                    type="checkbox"
                    checked={isSelected}
                    onChange={() => onToggleSelect(source.id)}
                    className="w-4 h-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-200 cursor-pointer accent-indigo-600"
                  />

                  {/* Icon */}
                  <div className="w-9 h-9 bg-slate-50 rounded-lg flex items-center justify-center flex-shrink-0">
                    <Icon size={17} className="text-slate-500" />
                  </div>

                  {/* Name */}
                  <div className="flex-1 min-w-0">
                    {isEditing ? (
                      <div className="flex items-center gap-2">
                        <input
                          type="text"
                          value={editingName}
                          onChange={e => setEditingName(e.target.value)}
                          className="flex-1 min-w-0 border border-indigo-200 rounded-lg px-2 py-1 text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-200"
                          autoFocus
                          onKeyDown={e => {
                            if (e.key === 'Enter') saveEdit(source.id)
                            if (e.key === 'Escape') cancelEdit()
                          }}
                        />
                        <button
                          onClick={() => saveEdit(source.id)}
                          className="p-1 text-emerald-500 hover:text-emerald-600 hover:bg-emerald-50 rounded"
                          disabled={validationResult?.valid === false}
                        >
                          <Check size={14} />
                        </button>
                        <button
                          onClick={cancelEdit}
                          className="p-1 text-slate-400 hover:text-slate-600 hover:bg-slate-100 rounded"
                        >
                          <X size={14} />
                        </button>
                        {validationResult && (
                          <span className={`text-xs ${validationResult.valid ? 'text-emerald-500' : 'text-red-500'}`}>
                            {validationResult.message}
                          </span>
                        )}
                      </div>
                    ) : (
                      <>
                        <p className="text-sm font-medium text-slate-700 truncate">{source.name}</p>
                        <p className="text-xs text-slate-400 mt-0.5">{new Date(source.created_at).toLocaleString()}</p>
                      </>
                    )}
                  </div>

                  {/* Status */}
                  <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${statusBg} ${statusColor}`}>
                    {source.status}
                  </span>

                  {/* Actions */}
                  {!isEditing && (
                    <>
                      {onRename && (
                        <button
                          onClick={() => startEdit(source)}
                          className="flex-shrink-0 p-1.5 text-slate-400 hover:text-indigo-500 hover:bg-indigo-50 rounded-lg transition"
                          title="重命名"
                        >
                          <Edit2 size={14} />
                        </button>
                      )}
                      {onDelete && (
                        <button
                          onClick={() => onDelete(source.id, source.name)}
                          className="flex-shrink-0 p-1.5 text-slate-400 hover:text-red-500 hover:bg-red-50 rounded-lg transition"
                          title="删除"
                        >
                          <Trash2 size={14} />
                        </button>
                      )}
                    </>
                  )}
                </div>
              )
            })}
          </div>
        </div>
      ))}
    </div>
  )
}

export default DataSourceTable
