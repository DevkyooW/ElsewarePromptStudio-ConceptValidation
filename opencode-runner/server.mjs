import { createServer } from 'node:http'
import { mkdir, rm } from 'node:fs/promises'
import { randomUUID } from 'node:crypto'
import { createOpencode } from '@opencode-ai/sdk/v2'
import Ajv from 'ajv'

const port = Number.parseInt(process.env.PORT || '4095', 10)
const maxBodyBytes = 2 * 1024 * 1024
const activeRuns = new Map()
const cancelledRuns = new Set()
const sandboxRoot = process.env.SANDBOX_ROOT || '/sandbox/runs'
const runTimeoutMs = Number.parseInt(process.env.RUN_TIMEOUT_MS || '180000', 10)

function sendJson(response, status, body) {
  response.writeHead(status, { 'content-type': 'application/json; charset=utf-8' })
  response.end(JSON.stringify(body))
}

async function readJson(request) {
  const chunks = []
  let size = 0
  for await (const chunk of request) {
    size += chunk.length
    if (size > maxBodyBytes) throw new Error('Request body exceeds 2 MB')
    chunks.push(chunk)
  }
  return JSON.parse(Buffer.concat(chunks).toString('utf8'))
}

function validateRun(body) {
  const provider = body?.provider
  if (!provider || typeof provider !== 'object') throw new Error('provider is required')
  for (const key of ['base_url', 'model', 'protocol']) {
    if (typeof provider[key] !== 'string' || !provider[key].trim()) throw new Error(`provider.${key} is required`)
  }
  if (!['openai', 'anthropic'].includes(provider.protocol)) throw new Error('provider.protocol must be openai or anthropic')
  if (typeof body.system !== 'string' || typeof body.prompt !== 'string') throw new Error('system and prompt are required')
}

function unwrap(value) {
  if (value?.error) {
    const message = value.error?.data?.message || value.error?.message || value.error?.name || 'OpenCode SDK request failed'
    throw new Error(String(message).slice(0, 1000))
  }
  return value?.data ?? value
}

function textFromMessage(data) {
  return (data?.parts || [])
    .filter((part) => part?.type === 'text' && typeof part.text === 'string')
    .map((part) => part.text)
    .join('')
    .trim()
}

function parseJsonText(text) {
  const cleaned = text.replace(/^```(?:json)?\s*/i, '').replace(/\s*```$/, '')
  return JSON.parse(cleaned)
}

function extractResult(message, schema) {
  const data = unwrap(message)
  const structured = data?.info?.structured
  const text = textFromMessage(data)
  if (schema) {
    let candidate = structured
    if (!candidate && text) {
      try {
        candidate = parseJsonText(text)
      } catch {
        throw new Error('OpenCode returned text, but it was not valid JSON')
      }
    }
    if (!candidate || typeof candidate !== 'object' || Array.isArray(candidate)) {
      const providerError = data?.info?.error?.data?.message || data?.info?.error?.name
      throw new Error(providerError ? `OpenCode did not return structured output: ${providerError}` : 'OpenCode did not return structured output')
    }
    const validate = new Ajv({ allErrors: true, strict: false }).compile(schema)
    if (!validate(candidate)) {
      const details = (validate.errors || []).slice(0, 5).map((error) => `${error.instancePath || '/'} ${error.message}`).join('; ')
      throw new Error(`OpenCode output failed JSON Schema validation: ${details}`)
    }
    return candidate
  }
  if (!text) throw new Error('OpenCode did not return text output')
  return text
}

async function executeRun(body) {
  validateRun(body)
  const externalRunId = typeof body.external_run_id === 'string' ? body.external_run_id : ''
  if (externalRunId && cancelledRuns.has(externalRunId)) throw new Error('OpenCode run was terminated')
  const providerId = 'elseware-9router'
  const modelId = body.provider.model
  const runDirectory = `${sandboxRoot}/${(externalRunId || randomUUID()).replace(/[^A-Za-z0-9_-]/g, '_')}`
  await mkdir(runDirectory, { recursive: true, mode: 0o700 })
  const npm = body.provider.protocol === 'anthropic' ? '@ai-sdk/anthropic' : '@ai-sdk/openai-compatible'
  const providerConfig = {
    npm,
    name: 'Elseware system model connection',
    options: {
      baseURL: body.provider.base_url.replace(/\/$/, ''),
      apiKey: body.provider.api_key || '',
    },
    models: { [modelId]: { name: modelId } },
  }

  // The OpenCode subprocess inherits cwd. Start it inside an empty per-run
  // workspace so project discovery cannot scan /app, node_modules, or mounts.
  const serviceDirectory = process.cwd()
  process.chdir(runDirectory)
  let opencode
  try {
    opencode = await createOpencode({
      hostname: '127.0.0.1',
      port: 4096,
      config: {
      provider: { [providerId]: providerConfig },
      enabled_providers: [providerId],
      model: `${providerId}/${modelId}`,
      autoupdate: false,
      share: 'disabled',
      snapshot: false,
      permission: {
        bash: 'deny',
        edit: 'deny',
        write: 'deny',
        external_directory: 'deny',
        webfetch: 'deny',
      },
      },
    })
  } finally {
    process.chdir(serviceDirectory)
  }

  try {
    const session = unwrap(await opencode.client.session.create({
      title: String(body.title || 'Elseware Agent Run').slice(0, 160),
    }))
    if (!session?.id) throw new Error('OpenCode did not create a session')
    if (externalRunId) {
      activeRuns.set(externalRunId, { opencode, sessionID: session.id })
      if (cancelledRuns.has(externalRunId)) {
        await opencode.client.session.abort({ sessionID: session.id })
        throw new Error('OpenCode run was terminated')
      }
    }
    const promptBody = {
      model: { providerID: providerId, modelID: modelId },
      system: body.system,
      tools: { bash: false, edit: false, write: false },
      parts: [{ type: 'text', text: body.prompt }],
    }
    if (body.schema) promptBody.format = { type: 'json_schema', schema: body.schema }
    let timeout
    const message = await Promise.race([
      opencode.client.session.prompt({ sessionID: session.id, ...promptBody }),
      new Promise((_, reject) => {
        timeout = setTimeout(async () => {
          try { await opencode.client.session.abort({ sessionID: session.id }) } catch { /* Server cleanup follows. */ }
          reject(new Error(`OpenCode run exceeded ${Math.round(runTimeoutMs / 1000)} seconds`))
        }, runTimeoutMs)
      }),
    ]).finally(() => clearTimeout(timeout))
    return extractResult(message, body.schema || null)
  } finally {
    if (externalRunId) activeRuns.delete(externalRunId)
    opencode.server.close()
    await rm(runDirectory, { recursive: true, force: true })
  }
}

// OpenCode's embedded server uses a fixed loopback port. Serializing runs keeps
// configurations and credentials isolated until per-run container jobs land.
let queue = Promise.resolve()
function enqueue(body) {
  const run = queue.then(() => executeRun(body))
  queue = run.catch(() => undefined)
  return run
}

const server = createServer(async (request, response) => {
  if (request.method === 'GET' && request.url === '/health') {
    sendJson(response, 200, { status: 'ok', sdk: '@opencode-ai/sdk' })
    return
  }
  const cancelMatch = request.url?.match(/^\/runs\/([A-Za-z0-9_-]+)$/)
  if (request.method === 'DELETE' && cancelMatch) {
    const externalRunId = cancelMatch[1]
    cancelledRuns.add(externalRunId)
    setTimeout(() => cancelledRuns.delete(externalRunId), 60 * 60 * 1000).unref()
    const active = activeRuns.get(externalRunId)
    if (active) {
      try { await active.opencode.client.session.abort({ sessionID: active.sessionID }) } catch { /* The session may already be ending. */ }
    }
    sendJson(response, 200, { status: 'terminated', active: Boolean(active) })
    return
  }
  if (request.method !== 'POST' || request.url !== '/runs') {
    sendJson(response, 404, { error: 'Not found' })
    return
  }
  try {
    const body = await readJson(request)
    const result = await enqueue(body)
    sendJson(response, 200, { result })
  } catch (error) {
    const message = error instanceof Error ? error.message : 'OpenCode run failed'
    sendJson(response, /required|must|exceeds|JSON/.test(message) ? 400 : 502, { error: message })
  }
})

server.listen(port, '0.0.0.0')
