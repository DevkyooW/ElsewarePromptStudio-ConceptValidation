import { createServer } from 'node:http'
import { createOpencode } from '@opencode-ai/sdk/v2'

const port = Number.parseInt(process.env.PORT || '4095', 10)
const maxBodyBytes = 2 * 1024 * 1024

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
  return value?.data ?? value
}

function extractResult(message, expectsSchema) {
  const data = unwrap(message)
  const structured = data?.info?.structured
  if (expectsSchema) {
    if (!structured || typeof structured !== 'object' || Array.isArray(structured)) {
      throw new Error('OpenCode did not return structured output')
    }
    return structured
  }
  const text = (data?.parts || [])
    .filter((part) => part?.type === 'text' && typeof part.text === 'string')
    .map((part) => part.text)
    .join('')
    .trim()
  if (!text) throw new Error('OpenCode did not return text output')
  return text
}

async function executeRun(body) {
  validateRun(body)
  const providerId = 'elseware-9router'
  const modelId = body.provider.model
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

  const opencode = await createOpencode({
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

  try {
    const session = unwrap(await opencode.client.session.create({
      body: { title: String(body.title || 'Elseware Agent Run').slice(0, 160) },
    }))
    if (!session?.id) throw new Error('OpenCode did not create a session')
    const promptBody = {
      model: { providerID: providerId, modelID: modelId },
      system: body.system,
      tools: { bash: false, edit: false, write: false },
      parts: [{ type: 'text', text: body.prompt }],
    }
    if (body.schema) promptBody.format = { type: 'json_schema', schema: body.schema }
    const message = await opencode.client.session.prompt({
      path: { sessionID: session.id },
      body: promptBody,
    })
    return extractResult(message, Boolean(body.schema))
  } finally {
    opencode.server.close()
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
