// All calls go to our own backend (/api/v1). The Gemini key never reaches the browser.
// Responses use the Assignment 2 format: {success, message, data} or {success:false, error:{code, message, details}}
const BASE = (import.meta.env.VITE_API_URL || '') + '/api/v1'

export async function api(path, { method = 'GET', body, token } = {}) {
  const res = await fetch(BASE + path, {
    method,
    headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  })
  const json = await res.json().catch(() => ({}))
  if (!res.ok || json.success === false) {
    const err = json.error || {}
    const details = err.details?.map(d => d.message).join(' ')
    throw new Error(details || err.message || `Error ${res.status}`)
  }
  return json.data
}
