import axios from 'axios'
import type { DataSource, CreateDataSourcePayload, OrchestrationTask, Ontology, ChatMessage, GraphNode, GraphEdge, GeneratedAPI, AnalysisBatch, BatchInfo, QASession, SourceField, OntologySourceMapping, DataCleaningConfig, ImportLog, FailedRecordsPage, DataType, TableNameValidationRequest, TableNameValidationResponse, AutoModelingDataSourceCreate, AutoModelingDataSourceResponse } from '@/types'

// 与 vite.config.ts base 一致，云服务器部署在 /ontologyagent 子路径下
const API_BASE = (import.meta.env.BASE_URL || '/').replace(/\/$/, '') + '/api/v1'
const client = axios.create({ baseURL: API_BASE, timeout: 300_000 })

// ── 数据源 ─────────────────────────────────
export const dataSources = {
  create: (payload: CreateDataSourcePayload) => client.post<DataSource>('/data-sources/', payload).then(r => r.data),

  upload: (file: File, name?: string) => {
    const form = new FormData()
    form.append('file', file)
    if (name) form.append('name', name)
    return client.post<DataSource>('/data-sources/upload', form).then(r => r.data)
  },

  uploadBatch: (files: File[]) => {
    const form = new FormData()
    files.forEach(f => form.append('files', f))
    return client.post<DataSource[]>('/data-sources/upload/batch', form).then(r => r.data)
  },

  list: () => client.get<DataSource[]>('/data-sources/').then(r => r.data),
  get: (id: string) => client.get<DataSource>(`/data-sources/${id}`).then(r => r.data),
  delete: (id: string) => client.delete<{ ok: boolean; message?: string; error?: string }>(`/data-sources/${id}`).then(r => r.data),
  batchDelete: (sourceIds: string[]) => client.post<{ ok: boolean; deleted_count: number; deleted_ids: string[] }>('/data-sources/batch-delete', { source_ids: sourceIds }).then(r => r.data),

  testConnection: (id: string) => client.post<{ ok: boolean; error?: string }>(`/data-sources/${id}/test-connection`).then(r => r.data),
  analyze:        (id: string) => client.post<OrchestrationTask>(`/data-sources/${id}/analyze`).then(r => r.data),
  getTask:        (sourceId: string, taskId: string) => client.get<OrchestrationTask>(`/data-sources/${sourceId}/task/${taskId}`).then(r => r.data),

  getFields: (sourceId: string) => client.get<{ fields: SourceField[] }>(`/data-sources/${sourceId}/fields`).then(r => r.data),

  // ── 批量分析 ──
  batchAnalyze: (sourceIds: string[]) =>
    client.post<{ batch_id: string; status: string; source_count: number }>('/data-sources/batch-analyze', { source_ids: sourceIds }).then(r => r.data),
  getBatch:     (batchId: string) => client.get<AnalysisBatch>(`/data-sources/batch/${batchId}`).then(r => r.data),
  listBatches:  () => client.get<BatchInfo[]>('/data-sources/batches').then(r => r.data),

  // ── 获取数据源的所有本体 ──
  getOntologies: (sourceId: string) =>
    client.get<OntologySourceMapping[]>(`/data-sources/${sourceId}/ontologies`).then(r => r.data),
}

// ── 本体 ────────────────────────────────────
export const ontologyApi = {
  list:    (batchId?: string) => client.get<Ontology[]>('/ontologies/', { params: batchId ? { batch_id: batchId } : {} }).then(r => r.data),
  get:     (id: string) => client.get<Ontology>(`/ontologies/${id}`).then(r => r.data),
  update:  (id: string, payload: Partial<Ontology>) => client.put<Ontology>(`/ontologies/${id}`, payload).then(r => r.data),
  publish: (id: string) => client.post<Ontology>(`/ontologies/${id}/publish`).then(r => r.data),
  getApis: (id: string) => client.get<GeneratedAPI[]>(`/ontologies/${id}/apis`).then(r => r.data),
  getGraph: (id: string) => client.get<{ nodes: GraphNode[]; edges: GraphEdge[] }>(`/ontologies/${id}/graph`).then(r => r.data),
  chat: (id: string, question: string, history: { role: string; content: string }[]) =>
    client.post<{ answer: string; sources: ChatMessage['sources']; cypher_query?: string | null }>(
      `/ontologies/${id}/chat`,
      { question, history }
    ).then(r => r.data),
  search: (id: string, query: string, topK = 5) =>
    client.post<{ results: unknown[] }>(`/ontologies/${id}/search`, { query, top_k: topK }).then(r => r.data),
  entities: (id: string, className?: string) =>
    client.get<{ entities: Record<string, unknown>[]; count: number }>(`/ontologies/${id}/entities`, { params: className ? { class_name: className } : {} }).then(r => r.data),

  // ── 生成中文名称和描述 ──
  generateLabel: (ontologyId: string, name: string, dataSourceId?: string) =>
    client.post<{ label: string; description: string }>(`/ontologies/${ontologyId}/generate-label`, { name, data_source_id: dataSourceId || null }).then(r => r.data),

  // ── 重新分析 ──
  reanalyze: (id: string, description: string, className?: string) =>
    client.post<Ontology>(`/ontologies/${id}/reanalyze`, { description, class_name: className || null }).then(r => r.data),

  // ── 打包 ──
  getPackageSpec: (ontologyIds: string[]) =>
    client.post<{ spec: Record<string, unknown> }>('/ontologies/package/spec', { ontology_ids: ontologyIds }).then(r => r.data),
  downloadPackage: async (ontologyIds: string[]) => {
    const r = await client.post('/ontologies/package/download', { ontology_ids: ontologyIds }, { responseType: 'blob' })
    const url = URL.createObjectURL(r.data as Blob)
    const a = document.createElement('a')
    a.href = url; a.download = 'ontology_package.zip'; a.click()
    URL.revokeObjectURL(url)
  },

  // ── 导入本体 ──
  import: (ontologyId: string, cleaningConfig: DataCleaningConfig) =>
    client.post<{ import_log_id: string; status: string }>(
      `/ontologies/${ontologyId}/import`,
      { cleaning_config: cleaningConfig }
    ).then(r => r.data),
}

// ── 智能问答应用 ────────────────────────────
export const qaApi = {
  createSession: (payload: { name: string; ontology_ids: string[] }) =>
    client.post<QASession>('/qa/sessions', payload).then(r => r.data),
  listSessions:  () => client.get<QASession[]>('/qa/sessions').then(r => r.data),
  getSession:    (id: string) => client.get<QASession>(`/qa/sessions/${id}`).then(r => r.data),
  updateSession: (id: string, payload: { name: string; ontology_ids: string[] }) =>
    client.put<QASession>(`/qa/sessions/${id}`, payload).then(r => r.data),
  deleteSession: (id: string) => client.delete(`/qa/sessions/${id}`).then(r => r.data),
  chat: (sessionId: string, question: string, history: { role: string; content: string }[]) =>
    client.post<{ answer: string; sources: { type: string; content: string }[]; ontology_id?: string }>(
      `/qa/sessions/${sessionId}/chat`,
      { question, history }
    ).then(r => r.data),
}

// ── 导入日志 API ────────────────────────────
export const importLogApi = {
  list: () =>
    client.get<ImportLog[]>('/import-logs/')
      .then(r => r.data),

  get: (logId: string) =>
    client.get<ImportLog>(`/import-logs/${logId}`)
      .then(r => r.data),

  getFailedRecords: (logId: string, page = 1, pageSize = 20, failureType?: string) =>
    client.get<FailedRecordsPage>(`/import-logs/${logId}/failed-records`, {
      params: { page, page_size: pageSize, ...(failureType ? { failure_type: failureType } : {}) }
    }).then(r => r.data),

  retry: (logId: string, records: any[], cleaningConfig: DataCleaningConfig) =>
    client.post(`/import-logs/${logId}/retry`, { records, cleaning_config: cleaningConfig })
      .then(r => r.data),

  delete: (logId: string) =>
    client.delete(`/import-logs/${logId}`)
      .then(r => r.data),
}

// ── 健康检查 ────────────────────────────────
const BASE_PATH = (import.meta.env.BASE_URL || '/').replace(/\/$/, '')
export const health = () => axios.get(BASE_PATH ? `${BASE_PATH}/health` : '/health').then(r => r.data)

// ── 自动建模 API ─────────────────────────────
export const autoModelingApi = {
  // 文件上传和分类
  uploadAndClassify: (files: File[]) => {
    const form = new FormData()
    files.forEach(f => form.append('files', f))
    return client.post<AutoModelingDataSourceResponse[]>('/auto-modeling/upload', form).then(r => r.data)
  },

  // 获取数据源列表（可按类型筛选）
  list: (dataType?: DataType) =>
    client.get<AutoModelingDataSourceResponse[]>('/auto-modeling/data-sources', {
      params: dataType ? { data_type: dataType } : {}
    }).then(r => r.data),

  // 重命名数据表（带校验）
  renameTable: (sourceId: string, request: TableNameValidationRequest) =>
    client.post<TableNameValidationResponse>(`/auto-modeling/data-sources/${sourceId}/rename`, request).then(r => r.data),

  // 删除单个数据源
  delete: (sourceId: string) =>
    client.delete<{ ok: boolean }>(`/auto-modeling/data-sources/${sourceId}`).then(r => r.data),

  // 批量删除数据源
  batchDelete: (sourceIds: string[]) =>
    client.post<{ ok: boolean; deleted_count: number }>('/auto-modeling/data-sources/batch-delete', { source_ids: sourceIds }).then(r => r.data),

  // 开始本体分析
  startAnalysis: (sourceIds: string[]) =>
    client.post<{ batch_id: string; status: string }>('auto-modeling/analyze', { source_ids: sourceIds }).then(r => r.data),
}
