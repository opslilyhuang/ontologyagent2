import { useT } from '@/i18n'
import type { DataCleaningOperator } from '@/types'

interface DataCleaningSelectorProps {
  selected: DataCleaningOperator[]
  onChange: (operators: DataCleaningOperator[]) => void
}

const CLEANING_OPERATORS: Array<{ name: string; label: string; description: string }> = [
  { name: 'remove_nulls', label: '去除空值行', description: '删除包含空值的记录' },
  { name: 'remove_duplicates', label: '去除重复数据', description: '删除完全重复的记录' },
  { name: 'fill_missing', label: '填充缺失值', description: '用默认值或统计值填充缺失数据' },
  { name: 'trim_whitespace', label: '删除空格', description: '去除文本字段前后的空格' },
  { name: 'normalize_case', label: '统一大小写', description: '统一文本的大小写格式' },
  { name: 'standardize_date', label: '日期格式标准化', description: '统一日期格式为 YYYY-MM-DD' },
  { name: 'validate_email', label: '邮箱格式校验', description: '验证并标记格式错误的邮箱' },
  { name: 'validate_phone', label: '电话号码格式校验', description: '验证并标记格式错误的电话号码' },
  { name: 'detect_outliers', label: '异常值检测', description: '检测并标记统计学异常值' },
  { name: 'mask_sensitive', label: '数据脱敏', description: '对敏感字段进行脱敏处理' },
]

export function DataCleaningSelector({ selected, onChange }: DataCleaningSelectorProps) {
  const { t } = useT()

  const handleToggle = (operatorName: string) => {
    const isSelected = selected.some(s => s.name === operatorName)

    if (isSelected) {
      onChange(selected.filter(s => s.name !== operatorName))
    } else {
      onChange([...selected, { name: operatorName, params: {} }])
    }
  }

  const handleParamChange = (operatorName: string, paramKey: string, value: any) => {
    onChange(selected.map(op => {
      if (op.name === operatorName) {
        return {
          ...op,
          params: { ...op.params, [paramKey]: value }
        }
      }
      return op
    }))
  }

  return (
    <div className="space-y-3">
      {CLEANING_OPERATORS.map(op => {
        const isSelected = selected.some(s => s.name === op.name)
        const currentOp = selected.find(s => s.name === op.name)

        return (
          <div
            key={op.name}
            className={`border rounded-lg p-3 transition cursor-pointer ${
              isSelected
                ? 'border-indigo-300 bg-indigo-50 hover:bg-indigo-100'
                : 'border-slate-200 hover:bg-slate-50'
            }`}
            onClick={() => handleToggle(op.name)}
          >
            <div className="flex items-start gap-3">
              <input
                type="checkbox"
                checked={isSelected}
                onChange={() => handleToggle(op.name)}
                className="mt-0.5 w-4 h-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-200 cursor-pointer accent-indigo-600"
                onClick={(e) => e.stopPropagation()}
              />
              <div className="flex-1">
                <div className="flex items-center justify-between">
                  <p className="font-medium text-sm text-slate-700">{op.label}</p>
                  {isSelected && (
                    <span className="text-xs text-indigo-600 font-medium">已选择</span>
                  )}
                </div>
                <p className="text-xs text-slate-500 mt-1">{op.description}</p>

                {/* 参数配置 */}
                {isSelected && op.name === 'fill_missing' && (
                  <div className="mt-2 pl-4">
                    <label className="text-xs text-slate-600">填充值：</label>
                    <input
                      type="text"
                      placeholder="默认值"
                      value={currentOp?.params?.value || ''}
                      onChange={(e) => handleParamChange(op.name, 'value', e.target.value)}
                      className="ml-2 border border-slate-200 rounded px-2 py-1 text-xs w-32"
                      onClick={(e) => e.stopPropagation()}
                    />
                  </div>
                )}

                {isSelected && op.name === 'normalize_case' && (
                  <div className="mt-2 pl-4">
                    <label className="text-xs text-slate-600">格式：</label>
                    <select
                      value={currentOp?.params?.case || 'lower'}
                      onChange={(e) => handleParamChange(op.name, 'case', e.target.value)}
                      className="ml-2 border border-slate-200 rounded px-2 py-1 text-xs"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <option value="lower">小写</option>
                      <option value="upper">大写</option>
                      <option value="title">首字母大写</option>
                    </select>
                  </div>
                )}
              </div>
            </div>
          </div>
        )
      })}
    </div>
  )
}

export default DataCleaningSelector
