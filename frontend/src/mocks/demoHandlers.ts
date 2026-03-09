/**
 * 纯前端演示用 Mock：拦截 /api/v1 请求，无需后端即可在 GitHub Pages 上完整演示流程。
 */
import { http, HttpResponse } from 'msw'

const BASE = (import.meta.env.BASE_URL || '/').replace(/\/$/, '')
const API = `${BASE}/api/v1`

// 内存状态，供多步演示串联
const state = {
  dataSources: [] as Array<{ id: string; name: string; type: string; status: string; created_at: string; updated_at: string }>,
  ontologies: [] as Array<Record<string, unknown>>,
  batches: {} as Record<string, { status: string; ontology_ids: string[]; source_ids: string[] }>,
  importLogs: [] as Array<Record<string, unknown>>,
  qaSessions: [] as Array<Record<string, unknown>>,
}

function uid() {
  return Math.random().toString(36).slice(2, 12)
}
function now() {
  return new Date().toISOString()
}

export const demoHandlers = [
  // ── health ──
  http.get(`${BASE}/health`, () => HttpResponse.json({ status: 'ok', version: '0.1.0-demo' })),

  // ── data-sources ──
  http.get(`${API}/data-sources/`, () => HttpResponse.json(state.dataSources)),
  http.get(`${API}/data-sources/:id`, ({ params }) => {
    const ds = state.dataSources.find(d => d.id === params.id)
    if (!ds) return new HttpResponse(null, { status: 404 })
    return HttpResponse.json(ds)
  }),
  http.post(`${API}/data-sources/upload`, async ({ request }) => {
    const form = await request.formData()
    const file = form.get('file') as File
    const name = (form.get('name') as string) || file?.name || '上传文件'
    const id = uid()
    const ds = { id, name, type: 'file', status: 'created', created_at: now(), updated_at: now() }
    state.dataSources.push(ds)
    return HttpResponse.json(ds)
  }),
  http.post(`${API}/data-sources/upload/batch`, async ({ request }) => {
    const form = await request.formData()
    const files = form.getAll('files') as File[]
    const list = files.map(f => {
      const id = uid()
      const ds = { id, name: f.name, type: 'file', status: 'created', created_at: now(), updated_at: now() }
      state.dataSources.push(ds)
      return ds
    })
    return HttpResponse.json(list)
  }),
  http.get(`${API}/data-sources/:id/fields`, () => HttpResponse.json({ fields: [] })),
  http.post(`${API}/data-sources/batch-analyze`, async ({ request }) => {
    const body = await request.json() as { source_ids: string[] }
    const batchId = uid()
    const sourceIds = body.source_ids || []
    const ontId = uid()
    state.ontologies.push({
      id: ontId,
      name: '演示本体',
      description: '由演示数据自动生成',
      status: 'draft',
      data_source_id: sourceIds[0] || '',
      batch_id: batchId,
      classes: [{ name: 'DemoClass', label: '演示类', description: '', properties: [{ name: 'id', type: 'string', is_primary_key: true }] }],
      relations: [],
      instances_count: 0,
      created_at: now(),
      updated_at: now(),
    })
    state.batches[batchId] = { status: 'completed', ontology_ids: [ontId], source_ids: sourceIds }
    return HttpResponse.json({ batch_id: batchId, status: 'running', source_count: sourceIds.length })
  }),
  http.get(`${API}/data-sources/batch/:batchId`, ({ params }) => {
    const b = state.batches[params.batchId as string]
    if (!b) return HttpResponse.json({ batch_id: params.batchId, status: 'running', progress: 50, current_stage: '分析中', source_ids: [], ontology_ids: [], error: null })
    return HttpResponse.json({
      batch_id: params.batchId,
      status: 'completed',
      progress: 100,
      current_stage: '完成',
      source_ids: b.source_ids,
      ontology_ids: b.ontology_ids,
      error: null,
    })
  }),
  http.get(`${API}/data-sources/batches`, () => HttpResponse.json([])),
  http.get(`${API}/data-sources/:id/ontologies`, () => HttpResponse.json([])),
  http.delete(`${API}/data-sources/:id`, () => HttpResponse.json({ ok: true })),
  http.post(`${API}/data-sources/:id/test-connection`, () => HttpResponse.json({ ok: true, error: null })),

  // ── ontologies ──
  http.get(`${API}/ontologies/`, ({ request }) => {
    const url = new URL(request.url)
    const batchId = url.searchParams.get('batch_id')
    const list = batchId ? state.ontologies.filter((o: Record<string, unknown>) => o.batch_id === batchId) : state.ontologies
    return HttpResponse.json(list)
  }),
  http.get(`${API}/ontologies/:id`, ({ params }) => {
    const o = state.ontologies.find((x: Record<string, unknown>) => x.id === params.id)
    if (!o) return new HttpResponse(null, { status: 404 })
    return HttpResponse.json(o)
  }),
  http.put(`${API}/ontologies/:id`, async ({ params, request }) => {
    const body = await request.json() as Record<string, unknown>
    const idx = state.ontologies.findIndex((x: Record<string, unknown>) => x.id === params.id)
    if (idx >= 0 && body.classes) state.ontologies[idx] = { ...state.ontologies[idx], ...body } as Record<string, unknown>
    return HttpResponse.json(state.ontologies[idx] || {})
  }),
  http.get(`${API}/ontologies/:id/apis`, () =>
    HttpResponse.json([
      { id: uid(), path: `${API}/ontologies/:id/entities`, method: 'GET', description: '查询实体' },
      { id: uid(), path: `${API}/ontologies/:id/search`, method: 'POST', description: '语义检索' },
    ])),
  http.post(`${API}/ontologies/package/spec`, async ({ request }) => {
    await request.json()
    return HttpResponse.json({ spec: { openapi: '3.0.0', info: { title: 'Ontology Agent Demo', version: '0.1.0' }, paths: {} } })
  }),
  http.post(`${API}/ontologies/package/download`, () => new HttpResponse(new Blob(['demo zip'], { type: 'application/zip' }), { status: 200, headers: { 'Content-Disposition': 'attachment; filename=ontology_package.zip' } })),
  http.post(`${API}/ontologies/:id/import`, async ({ request }) => {
    await request.json()
    const logId = uid()
    state.importLogs.push({ id: logId, ontology_id: '', status: 'completed', total_records: 10, success_count: 10, failure_count: 0, failure_summary: {}, cleaning_config: { operators: [] }, failed_records: [], error_summary: '', created_at: now(), updated_at: now() })
    return HttpResponse.json({ import_log_id: logId, status: 'running' })
  }),
  http.post(`${API}/ontologies/:id/generate-label`, () => HttpResponse.json({ label: '演示标签', description: '演示描述' })),

  // ── qa ──
  http.get(`${API}/qa/sessions`, () => HttpResponse.json(state.qaSessions)),
  http.post(`${API}/qa/sessions`, async ({ request }) => {
    const body = await request.json() as { name: string; ontology_ids: string[] }
    const id = uid()
    const session = { id, name: body.name || '新会话', ontology_ids: body.ontology_ids || [], api_key: 'demo-api-key-' + uid(), embed_url: `/qa/embed/${id}`, status: 'active', created_at: now() }
    state.qaSessions.push(session)
    return HttpResponse.json(session)
  }),
  http.get(`${API}/qa/sessions/:id`, ({ params }) => {
    const s = state.qaSessions.find((x: Record<string, unknown>) => x.id === params.id)
    if (!s) return new HttpResponse(null, { status: 404 })
    return HttpResponse.json(s)
  }),
  http.post(`${API}/qa/sessions/:id/chat`, () =>
    HttpResponse.json({ answer: '这是演示模式的回复。接入真实后端后可获得基于本体的智能问答。', sources: [] })),

  // ── import-logs ──
  http.get(`${API}/import-logs/`, () => HttpResponse.json(state.importLogs)),
  http.get(`${API}/import-logs/:id`, ({ params }) => {
    const log = state.importLogs.find((x: Record<string, unknown>) => x.id === params.id)
    if (!log) return new HttpResponse(null, { status: 404 })
    return HttpResponse.json(log)
  }),
  http.get(`${API}/import-logs/:id/failed-records`, () => HttpResponse.json({ records: [], total: 0, page: 1, page_size: 20 })),

  // ── mcp ──
  http.get(`${API}/mcp/config`, ({ request }) => {
    const base = new URL(request.url).origin + BASE
    return HttpResponse.json({
      sse_url: `${base}/api/v1/mcp/sse`,
      cursor_config: { mcpServers: { 'ontology-agent': { url: `${base}/api/v1/mcp/sse`, transport: 'streamable-http' } } },
      description: 'Ontology Agent MCP (demo)',
    })
  }),
]
