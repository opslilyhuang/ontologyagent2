import { useState, useRef } from 'react'
import { Upload, Loader2, FileText, Image, FileText as FileIcon } from 'lucide-react'
import { useT } from '@/i18n'
import type { DataType } from '@/types'

const FILE_TYPE_MAP: Record<DataType, string[]> = {
  structured: ['csv', 'xlsx', 'xls', 'json'],
  unstructured: ['pdf', 'docx', 'doc', 'txt'],
  image: ['png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp'],
  unknown: []
}

interface FileWithDataType {
  file: File
  dataType: DataType
}

interface FileUploaderProps {
  onUpload: (files: File[]) => Promise<void>
  uploading?: boolean
  accept?: string
  multiple?: boolean
  className?: string
}

export function FileUploader({
  onUpload,
  uploading = false,
  accept = '.csv,.xlsx,.xls,.json,.pdf,.docx,.txt,.png,.jpg,.jpeg',
  multiple = true,
  className = ''
}: FileUploaderProps) {
  const { t } = useT()
  const [dragOver, setDragOver] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)

  const classifyFile = (file: File): DataType => {
    const ext = file.name.split('.').pop()?.toLowerCase() || ''
    for (const [type, exts] of Object.entries(FILE_TYPE_MAP)) {
      if (exts.includes(ext)) return type as DataType
    }
    return 'unknown'
  }

  const handleFiles = async (files: FileList | File[]) => {
    const arr = Array.from(files)
    if (arr.length === 0) return
    await onUpload(arr)
  }

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) handleFiles(e.target.files)
    e.target.value = ''
  }

  const onDragOver  = (e: React.DragEvent) => { e.preventDefault(); setDragOver(true)  }
  const onDragLeave = (e: React.DragEvent) => { e.preventDefault(); setDragOver(false) }
  const onDrop      = (e: React.DragEvent) => {
    e.preventDefault(); setDragOver(false)
    if (e.dataTransfer.files) handleFiles(e.dataTransfer.files)
  }

  return (
    <div className={className}>
      <div
        onDragOver={onDragOver}
        onDragLeave={onDragLeave}
        onDrop={onDrop}
        onClick={() => fileRef.current?.click()}
        className={`border-2 border-dashed rounded-xl p-10 text-center cursor-pointer transition-all ${
          dragOver
            ? 'border-indigo-400 bg-indigo-50'
            : 'border-slate-200 hover:border-indigo-300 hover:bg-indigo-50'
        }`}
      >
        <div className="w-12 h-12 bg-slate-100 rounded-xl flex items-center justify-center mx-auto mb-3">
          <Upload size={22} className="text-slate-400" />
        </div>
        <p className="text-sm font-medium text-slate-700">{t('ingest.upload.hint')}</p>
        <p className="text-xs text-slate-400 mt-1">{t('ingest.upload.formats')}</p>
      </div>
      <input
        ref={fileRef}
        type="file"
        className="hidden"
        multiple={multiple}
        onChange={handleFileChange}
        accept={accept}
      />
      {uploading && (
        <div className="flex items-center gap-2 mt-3 text-sm text-indigo-500">
          <Loader2 size={15} className="animate-spin" /> {t('ingest.uploading')}
        </div>
      )}
    </div>
  )
}

export default FileUploader
