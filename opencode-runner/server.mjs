import { createServer } from 'node:http'
import { mkdir, rm, writeFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import { createOpencode } from '@opencode-ai/sdk/v2'
import Ajv from 'ajv'

const port = Number.parseInt(process.env.PORT || '4095', 10)
const maxBodyBytes = 2 * 1024 * 1024
const activeRuns = new Map()
const cancelledRuns = new Set()
const sandboxRoot = process.env.SANDBOX_ROOT || '/sandbox/runs'
const idleTimeoutMs = Number.parseInt(process.env.IDLE_TIMEOUT_MS || '180000', 10)
let cachedRuntime = null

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

async function runtimeFor(provider) {
  const providerId = 'elseware-9router'
  const modelId = provider.model
  const key = createHash('sha256').update(JSON.stringify(provider)).digest('hex')
  if (cachedRuntime?.key === key) return cachedRuntime.opencode
  if (cachedRuntime) {
    cachedRuntime.opencode.server.close()
    cachedRuntime = null
  }
  const runtimeDirectory = `${sandboxRoot}/runtime`
  await rm(runtimeDirectory, { recursive: true, force: true })
  await mkdir(runtimeDirectory, { recursive: true, mode: 0o700 })
  // OpenCode discovers a project by walking upward. A minimal repository
  // boundary prevents discovery from escaping the sandbox and scanning `/`.
  await mkdir(`${runtimeDirectory}/.git/refs/heads`, { recursive: true, mode: 0o700 })
  await writeFile(`${runtimeDirectory}/.git/HEAD`, 'ref: refs/heads/sandbox\n', { mode: 0o600 })
  await writeFile(`${runtimeDirectory}/.git/config`, '[core]\n\trepositoryformatversion = 0\n\tbare = false\n', { mode: 0o600 })
  const npm = provider.protocol === 'anthropic' ? '@ai-sdk/anthropic' : '@ai-sdk/openai-compatible'
  const providerConfig = {
    npm,
    name: 'Elseware system model connection',
    options: {
      baseURL: provider.base_url.replace(/\/$/, ''),
      apiKey: provider.api_key || '',
    },
    models: { [modelId]: { name: modelId } },
  }

  // Keep one process in the empty sandbox. Starting the OpenCode binary reads
  // hundreds of MB from its image, so per-task cold starts can saturate disks.
  const serviceDirectory = process.cwd()
  process.chdir(runtimeDirectory)
  let opencode
  try {
    opencode = await createOpencode({
      hostname: '127.0.0.1',
      port: 4096,
      timeout: 120000,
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
  cachedRuntime = { key, opencode }
  return opencode
}

async function executeRun(body) {
  validateRun(body)
  const externalRunId = typeof body.external_run_id === 'string' ? body.external_run_id : ''
  if (externalRunId && cancelledRuns.has(externalRunId)) throw new Error('OpenCode run was terminated')
  const providerId = 'elseware-9router'
  const modelId = body.provider.model
  const opencode = await runtimeFor(body.provider)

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
    let idleTimer
    let rejectIdle
    const idleTimeout = new Promise((_, reject) => { rejectIdle = reject })
    const resetIdleTimeout = () => {
      clearTimeout(idleTimer)
      idleTimer = setTimeout(async () => {
        try { await opencode.client.session.abort({ sessionID: session.id }) } catch { /* Server cleanup follows. */ }
        rejectIdle(new Error(`OpenCode produced no response for ${Math.round(idleTimeoutMs / 1000)} seconds`))
      }, idleTimeoutMs)
    }
    const subscription = await opencode.client.event.subscribe()
    const eventTask = (async () => {
      for await (const event of subscription.stream) {
        if (event?.properties?.sessionID === session.id) resetIdleTimeout()
      }
    })().catch(() => undefined)
    resetIdleTimeout()
    const message = await Promise.race([
      opencode.client.session.prompt({ sessionID: session.id, ...promptBody }),
      idleTimeout,
    ]).finally(async () => {
      clearTimeout(idleTimer)
      await subscription.stream.return()
      await eventTask
    })
    return extractResult(message, body.schema || null)
  } finally {
    if (externalRunId) activeRuns.delete(externalRunId)
  }
}

// OpenCode's embedded server uses a fixed loopback port. Runs are serialized;
// each receives a distinct session inside the same tightly confined runtime.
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
