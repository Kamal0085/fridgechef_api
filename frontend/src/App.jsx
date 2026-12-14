import { useCallback, useEffect, useState } from 'react'
import { api } from './api'

const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
const inAWeek = () => new Date(Date.now() + 7 * 86400000).toISOString().slice(0, 10)

function Toast({ toast }) {
  if (!toast) return null
  const color = toast.type === 'error' ? 'bg-rose-600' : 'bg-emerald-600'
  return <div className={`fixed bottom-6 right-6 z-50 rounded-xl px-4 py-3 text-white shadow-lg ${color}`}>{toast.text}</div>
}

function Card({ children, className = '' }) {
  return <div className={`rounded-2xl border border-stone-200 bg-white p-5 shadow-sm ${className}`}>{children}</div>
}

const btn = 'rounded-lg px-4 py-2 font-medium transition active:scale-95 disabled:opacity-50'
const primary = `${btn} bg-emerald-600 text-white hover:bg-emerald-700`
const ghost = `${btn} border border-stone-300 hover:bg-stone-100`
const input = 'rounded-lg border border-stone-300 px-3 py-2 outline-none focus:border-emerald-500 focus:ring-2 focus:ring-emerald-100'

// ---------- UC1: login / register ----------
function AuthPage({ onAuth, notify }) {
  const [mode, setMode] = useState('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    try {
      onAuth(await api(`/auth/${mode}`, { method: 'POST', body: { email, password } }))
    } catch (err) { notify(err.message, 'error') } finally { setBusy(false) }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-emerald-50 to-amber-50 p-4">
      <Card className="w-full max-w-sm">
        <div className="mb-6 text-center">
          <div className="text-4xl">🥕</div>
          <h1 className="text-2xl font-bold">FridgeChef</h1>
          <p className="text-sm text-stone-500">Cook with what you already have</p>
        </div>
        <form onSubmit={submit} className="flex flex-col gap-3">
          <input className={input} type="email" placeholder="Email" value={email} onChange={e => setEmail(e.target.value)} required />
          <input className={input} type="password" placeholder="Password (min 8 characters)" value={password} onChange={e => setPassword(e.target.value)} required />
          <button className={primary} disabled={busy}>{mode === 'login' ? 'Log in' : 'Create account'}</button>
        </form>
        <button className="mt-4 w-full text-sm text-emerald-700 hover:underline" onClick={() => setMode(mode === 'login' ? 'register' : 'login')}>
          {mode === 'login' ? 'No account? Sign up' : 'Have an account? Log in'}
        </button>
      </Card>
    </div>
  )
}

// ---------- UC2: pantry ----------
function Pantry({ token, notify }) {
  const [items, setItems] = useState([])
  const [form, setForm] = useState({ name: '', quantity: 1, expiryDate: inAWeek() })
  const load = useCallback(() => api('/ingredients', { token }).then(setItems).catch(e => notify(e.message, 'error')), [token, notify])
  useEffect(() => { load() }, [load])

  async function add(e) {
    e.preventDefault()
    try {
      await api('/ingredients', { method: 'POST', token, body: { name: form.name, quantity: Number(form.quantity), expiryDate: form.expiryDate } })
      setForm({ name: '', quantity: 1, expiryDate: inAWeek() })
      notify('Ingredient added'); load()
    } catch (err) { notify(err.message, 'error') }
  }
  async function remove(id) {
    await api(`/ingredients/${id}`, { method: 'DELETE', token }); load()
  }
  async function changeQty(item, delta) {
    const quantity = item.quantity + delta
    if (quantity <= 0) return remove(item.id)
    try { await api(`/ingredients/${item.id}`, { method: 'PUT', token, body: { name: item.name, quantity, expiryDate: item.expiryDate } }); load() }
    catch (err) { notify(err.message, 'error') }
  }
  const soon = d => d && (new Date(d) - new Date()) / 86400000 <= 2

  return (
    <div className="grid gap-6 md:grid-cols-[320px_1fr]">
      <Card>
        <h2 className="mb-3 text-lg font-semibold">Add ingredient</h2>
        <form onSubmit={add} className="flex flex-col gap-3">
          <input className={input} placeholder="e.g. Eggs" value={form.name} onChange={e => setForm({ ...form, name: e.target.value })} required />
          <label className="text-sm text-stone-500">Quantity
            <input className={`${input} mt-1 w-full`} type="number" step="any" value={form.quantity} onChange={e => setForm({ ...form, quantity: e.target.value })} />
          </label>
          <label className="text-sm text-stone-500">Expiry date
            <input className={`${input} mt-1 w-full`} type="date" value={form.expiryDate} onChange={e => setForm({ ...form, expiryDate: e.target.value })} />
          </label>
          <button className={primary}>Add to pantry</button>
        </form>
      </Card>
      <Card>
        <h2 className="mb-3 text-lg font-semibold">My pantry <span className="text-stone-400">({items.length})</span></h2>
        {items.length === 0 && <p className="text-stone-500">Your pantry is empty. Add what's in your fridge.</p>}
        <ul className="divide-y divide-stone-100">
          {items.map(i => (
            <li key={i.id} className="flex items-center gap-3 py-2">
              <span className="flex-1 font-medium">{i.name}</span>
              <span className={`rounded-full px-2 py-0.5 text-xs ${soon(i.expiryDate) ? 'bg-amber-100 text-amber-800' : 'bg-stone-100 text-stone-500'}`}>{soon(i.expiryDate) ? 'expires' : 'until'} {i.expiryDate}</span>
              <button className="h-7 w-7 rounded-full border hover:bg-stone-100" onClick={() => changeQty(i, -1)}>−</button>
              <span className="w-10 text-center text-sm">{i.quantity}</span>
              <button className="h-7 w-7 rounded-full border hover:bg-stone-100" onClick={() => changeQty(i, 1)}>+</button>
              <button className="text-sm text-rose-600 hover:underline" onClick={() => remove(i.id)}>Delete</button>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  )
}

// ---------- UC3: AI suggestions ----------
function RecipeCard({ r, onPlan }) {
  const [day, setDay] = useState(0)
  return (
    <Card className="flex flex-col">
      <div className="mb-2 flex items-start justify-between gap-2">
        <h3 className="text-lg font-semibold">{r.title}</h3>
        <span className={`rounded-full px-2 py-0.5 text-xs ${r.source === 'ai' ? 'bg-violet-100 text-violet-700' : 'bg-stone-100 text-stone-600'}`}>{r.source === 'ai' ? '✨ AI' : 'Recipe book'}</span>
      </div>
      <p className="mb-3 text-sm text-stone-500">⏱ {r.minutes} min · {r.difficulty}</p>
      <div className="mb-3 flex flex-wrap gap-1">
        {r.ingredients.map(i => (
          <span key={i} className={`rounded-full px-2 py-0.5 text-xs ${r.missing.includes(i) ? 'bg-rose-50 text-rose-700' : 'bg-emerald-50 text-emerald-700'}`}>{r.missing.includes(i) ? '✗' : '✓'} {i}</span>
        ))}
      </div>
      <ol className="mb-4 list-decimal space-y-1 pl-5 text-sm">{r.steps.map((s, k) => <li key={k}>{s}</li>)}</ol>
      {onPlan && (
        <div className="mt-auto flex gap-2">
          <select className={`${input} py-1`} value={day} onChange={e => setDay(Number(e.target.value))}>{DAYS.map((d, k) => <option key={d} value={k}>{d}</option>)}</select>
          <button className={`${ghost} flex-1 py-1`} onClick={() => onPlan(r.id, day)}>Add to meal plan</button>
        </div>
      )}
    </Card>
  )
}

function Suggestions({ token, notify }) {
  const [data, setData] = useState(null)
  const [busy, setBusy] = useState(false)
  async function go() {
    setBusy(true)
    try { setData(await api('/recipes/suggestions', { method: 'POST', token })) }
    catch (err) { notify(err.message, 'error') } finally { setBusy(false) }
  }
  async function plan(recipe_id, day) {
    try { await api('/meal-plan', { method: 'POST', token, body: { recipeId: recipe_id, day } }); notify(`Added to ${DAYS[day]}`) }
    catch (err) { notify(err.message, 'error') }
  }
  return (
    <div className="space-y-4">
      <Card className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">What can I cook?</h2>
          <p className="text-sm text-stone-500">AI reads your pantry and suggests up to 3 recipes.</p>
        </div>
        <button className={primary} onClick={go} disabled={busy}>{busy ? 'Thinking…' : '✨ Suggest recipes'}</button>
      </Card>
      {data?.fallbackReason && <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-800">⚠️ {data.fallbackReason}</div>}
      {data && data.recipes.length === 0 && <p className="text-stone-500">No matching recipes. Try adding more ingredients.</p>}
      <div className="grid gap-4 md:grid-cols-3">{data?.recipes.map(r => <RecipeCard key={r.id} r={r} onPlan={plan} />)}</div>
    </div>
  )
}

// ---------- UC4: meal plan + shopping list ----------
function Plan({ token, notify }) {
  const [plan, setPlan] = useState([])
  const [list, setList] = useState([])
  const [checked, setChecked] = useState({})
  const load = useCallback(async () => {
    try {
      setPlan(await api('/meal-plan', { token }))
      setList(await api('/shopping-list', { token }))
    } catch (e) { notify(e.message, 'error') }
  }, [token, notify])
  useEffect(() => { load() }, [load])
  async function remove(id) { await api(`/meal-plan/${id}`, { method: 'DELETE', token }); load() }

  return (
    <div className="grid gap-6 md:grid-cols-[1fr_300px]">
      <Card>
        <h2 className="mb-3 text-lg font-semibold">This week's dinners</h2>
        <div className="grid gap-2">
          {DAYS.map((d, k) => {
            const e = plan.find(p => p.day === k)
            return (
              <div key={d} className="flex items-center gap-3 rounded-xl bg-stone-50 px-3 py-2">
                <span className="w-10 font-semibold text-stone-500">{d}</span>
                {e ? <>
                  <span className="flex-1">{e.recipe.title} <span className="text-xs text-stone-400">· {e.recipe.minutes} min</span></span>
                  <button className="text-sm text-rose-600 hover:underline" onClick={() => remove(e.id)}>Remove</button>
                </> : <span className="flex-1 text-sm text-stone-400">Nothing planned</span>}
              </div>
            )
          })}
        </div>
      </Card>
      <Card>
        <h2 className="mb-3 text-lg font-semibold">🛒 Shopping list</h2>
        {list.length === 0 ? <p className="text-sm text-stone-500">You have everything for your plan.</p> :
          <ul className="space-y-1">{list.map(i => (
            <li key={i}><label className="flex items-center gap-2 capitalize">
              <input type="checkbox" className="accent-emerald-600" checked={!!checked[i]} onChange={() => setChecked({ ...checked, [i]: !checked[i] })} />
              <span className={checked[i] ? 'text-stone-400 line-through' : ''}>{i}</span>
            </label></li>))}
          </ul>}
      </Card>
    </div>
  )
}

// ---------- UC5: admin + monitoring ----------
function Admin({ token, notify }) {
  const [users, setUsers] = useState([])
  const [m, setM] = useState(null)
  const load = useCallback(async () => {
    try {
      setUsers(await api('/admin/users', { token }))
      setM(await api('/admin/metrics', { token }))
    } catch (e) { notify(e.message, 'error') }
  }, [token, notify])
  useEffect(() => { load(); const t = setInterval(load, 5000); return () => clearInterval(t) }, [load])

  async function block(u) {
    try { await api(`/admin/users/${u.id}`, { method: 'PATCH', token, body: { blocked: !u.isBlocked } }); load() }
    catch (e) { notify(e.message, 'error') }
  }
  async function outage(on) { await api('/admin/ai-outage', { method: 'POST', token, body: { on } }); notify(on ? 'AI outage simulation ON' : 'AI back to normal'); load() }
  async function check() { const r = await api('/admin/alerts/check', { method: 'POST', token }); notify(r.fired.length ? `${r.fired.length} alert(s) sent` : 'No rule breached'); load() }
  const fmt = (v, u) => v == null ? '—' : `${u === 's' ? v.toFixed(1) : Math.round(v)}${u}`

  return (
    <div className="space-y-6">
      <Card>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">Monitoring</h2>
          <div className="flex gap-2">
            <button className={ghost} onClick={() => outage(!m?.aiOutageSimulated)}>{m?.aiOutageSimulated ? 'Stop AI outage' : 'Simulate AI outage'}</button>
            <button className={primary} onClick={check}>Check alerts now</button>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-stone-500"><tr><th className="py-1">Metric</th><th>Type</th><th>Value</th><th>Threshold</th><th>Window</th><th>Status</th></tr></thead>
            <tbody>{m?.metrics.map(x => (
              <tr key={x.name} className="border-t border-stone-100" title={x.reason}>
                <td className="py-2 font-medium">{x.name}</td><td>{x.category}</td><td>{fmt(x.value, x.unit)}</td>
                <td>{x.op} {x.threshold}{x.unit}</td><td>{x.window}</td>
                <td>{x.breached ? <span className="rounded-full bg-rose-100 px-2 py-0.5 text-rose-700">ALERT</span> : <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-emerald-700">OK</span>}</td>
              </tr>))}</tbody>
          </table>
        </div>
        {m?.alerts.length > 0 && <div className="mt-4 space-y-2">
          <h3 className="font-semibold">Alerts</h3>
          {m.alerts.map((a, k) => <pre key={k} className="whitespace-pre-wrap rounded-lg bg-stone-900 p-3 text-xs text-stone-100">{a.time}{'\n'}{a.message}</pre>)}
        </div>}
      </Card>
      <Card>
        <h2 className="mb-3 text-lg font-semibold">Users</h2>
        <ul className="divide-y divide-stone-100">{users.map(u => (
          <li key={u.id} className="flex items-center gap-3 py-2">
            <span className="flex-1">{u.email}</span>
            <span className="text-xs text-stone-500">{u.role}</span>
            {u.role !== 'admin' && <button className={`${btn} py-1 text-sm ${u.isBlocked ? 'bg-emerald-100 text-emerald-800' : 'bg-rose-100 text-rose-700'}`} onClick={() => block(u)}>{u.isBlocked ? 'Unblock' : 'Block'}</button>}
          </li>))}
        </ul>
      </Card>
    </div>
  )
}

export default function App() {
  const [session, setSession] = useState(() => JSON.parse(localStorage.getItem('fc_session_v1') || 'null'))
  const [tab, setTab] = useState('pantry')
  const [toast, setToast] = useState(null)
  const notify = useCallback((text, type = 'ok') => { setToast({ text, type }); setTimeout(() => setToast(null), 3000) }, [])

  // Admins get a live alert banner on every tab (polls the monitoring endpoint).
  const [alert, setAlert] = useState(null)
  const [seen, setSeen] = useState(null)
  useEffect(() => {
    if (session?.role !== 'admin') return
    const poll = async () => {
      try {
        const m = await api('/admin/metrics', { token: session.accessToken })
        const latest = m.alerts[0]
        if (latest && seen !== null && latest.time + latest.message !== seen) setAlert(latest)
        setSeen(latest ? latest.time + latest.message : '')
      } catch { /* ignore */ }
    }
    poll(); const t = setInterval(poll, 5000); return () => clearInterval(t)
  }, [session, seen])

  function onAuth(s) { localStorage.setItem('fc_session_v1', JSON.stringify(s)); setSession(s) }
  function logout() { localStorage.removeItem('fc_session_v1'); setSession(null); setTab('pantry'); setAlert(null); setSeen(null) }

  if (!session) return <><AuthPage onAuth={onAuth} notify={notify} /><Toast toast={toast} /></>

  const tabs = [['pantry', '🧺 Pantry'], ['suggest', '✨ Recipes'], ['plan', '📅 Plan & list'], ...(session.role === 'admin' ? [['admin', '📊 Admin']] : [])]
  const props = { token: session.accessToken, notify }
  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-10 border-b border-stone-200 bg-white/80 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-4 px-4 py-3">
          <span className="text-xl font-bold">🥕 FridgeChef</span>
          <nav className="flex flex-1 gap-1">
            {tabs.map(([k, label]) => <button key={k} onClick={() => setTab(k)} className={`rounded-lg px-3 py-1.5 text-sm font-medium ${tab === k ? 'bg-emerald-100 text-emerald-800' : 'text-stone-600 hover:bg-stone-100'}`}>{label}</button>)}
          </nav>
          <span className="text-sm text-stone-500">{session.email}</span>
          <button className="text-sm text-stone-600 hover:underline" onClick={logout}>Log out</button>
        </div>
      </header>
      {alert && (
        <div className="mx-auto mt-4 flex max-w-6xl items-start gap-3 rounded-xl border border-rose-300 bg-rose-50 p-4 text-rose-800 shadow">
          <span className="text-2xl">🚨</span>
          <pre className="flex-1 whitespace-pre-wrap font-sans text-sm">{alert.time} {alert.message}</pre>
          <button className="text-sm font-medium hover:underline" onClick={() => setAlert(null)}>Dismiss</button>
        </div>
      )}
      <main className="mx-auto max-w-6xl p-4 md:p-6">
        {tab === 'pantry' && <Pantry {...props} />}
        {tab === 'suggest' && <Suggestions {...props} />}
        {tab === 'plan' && <Plan {...props} />}
        {tab === 'admin' && <Admin {...props} />}
      </main>
      <Toast toast={toast} />
    </div>
  )
}
