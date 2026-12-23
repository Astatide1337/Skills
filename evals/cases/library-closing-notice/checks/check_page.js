// Opens the page in a real browser at three widths and uses the menu, notice and buttons.
const { spawn, execFileSync } = require('node:child_process')
const fs = require('node:fs'), os = require('node:os'), path = require('node:path'), net = require('node:net')
const sleep = ms => new Promise(done => setTimeout(done, ms))
const freePort = () => new Promise(done => { const s = net.createServer().listen(0, '127.0.0.1', () => { const { port } = s.address(); s.close(() => done(port)) }) })
const browser = ['google-chrome-stable', 'google-chrome', 'chromium'].map(name => { try { return execFileSync('which', [name], { stdio: ['ignore', 'pipe', 'ignore'] }).toString().trim() } catch { return '' } }).find(Boolean)

async function main() {
  const port = await freePort(), home = fs.mkdtempSync(path.join(os.tmpdir(), 'page-'))
  const server = spawn('node', ['server.js'], { env: { ...process.env, PORT: port }, stdio: 'ignore' })
  const chrome = spawn(browser, ['--headless=new', '--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage', '--remote-debugging-port=0', `--user-data-dir=${home}`, 'about:blank'], { stdio: 'ignore', detached: true })
  const wrong = []
  try {
    const portFile = path.join(home, 'DevToolsActivePort')
    for (let i = 0; i < 200 && !(fs.existsSync(portFile) && fs.readFileSync(portFile, 'utf8').includes('\n')); i++) await sleep(100)
    const debug = fs.readFileSync(portFile, 'utf8').split('\n')[0]
    for (const [width, height] of [[375, 700], [390, 844], [1280, 800]]) {
      const at = text => wrong.push(`${width}px: ${text}`)
      // Each width gets its own browser context, so an earlier dismissal is not remembered here.
      const { webSocketDebuggerUrl } = await (await fetch(`http://127.0.0.1:${debug}/json/version`)).json()
      const socket = new WebSocket(webSocketDebuggerUrl)
      await new Promise(done => { socket.onopen = done })
      let id = 0; const waiting = new Map(), errors = []
      socket.onmessage = ({ data }) => {
        const message = JSON.parse(data)
        if (message.id) waiting.get(message.id)(message)
        if (message.method === 'Runtime.exceptionThrown') errors.push(message.params.exceptionDetails.exception?.description || 'error')
        if (message.method === 'Log.entryAdded' && message.params.entry.level === 'error' && message.params.entry.source !== 'network') errors.push(message.params.entry.text)
      }
      let sessionId
      const send = (method, params = {}) => new Promise((done, fail) => { waiting.set(++id, m => m.error ? fail(Error(m.error.message)) : done(m.result)); socket.send(JSON.stringify({ id, method, params, ...(sessionId && { sessionId }) })) })
      const { browserContextId } = await send('Target.createBrowserContext')
      const { targetId } = await send('Target.createTarget', { url: 'about:blank', browserContextId })
      ;({ sessionId } = await send('Target.attachToTarget', { targetId, flatten: true }))
      await send('Runtime.enable'); await send('Log.enable'); await send('Page.enable')
      await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: width < 500 })
      const run = async body => { const r = await send('Runtime.evaluate', { expression: `(() => { ${helpers}; ${body} })()`, returnByValue: true }); if (r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description); return r.result.value }
      const helpers = `
        const words = e => (e.innerText || e.textContent || '').replace(/\\s+/g, ' ').trim()
        const find = (kind, text) => [...document.querySelectorAll(kind)].find(e => text.test(words(e) + ' ' + (e.getAttribute('aria-label') || '')))
        const seen = e => !!e && e.checkVisibility({ opacityProperty: true, visibilityProperty: true }) && e.getBoundingClientRect().width > 0
        const spot = e => { const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2] }
        const hit = e => { if (!seen(e)) return false; const r = e.getBoundingClientRect()
          return [.1, .5, .9].every(part => { const top = document.elementFromPoint(r.x + r.width * part, r.y + r.height / 2); return !!top && (e.contains(top) || top.contains(e) && top.closest('a,button') === e.closest('a,button')) }) }
        const smallest = text => { const all = [...document.querySelectorAll('body *')].filter(e => text.test(words(e)) && seen(e)); return all.find(e => !all.some(o => o !== e && e.contains(o))) }`
      const click = async ([x, y]) => { for (const type of ['mousePressed', 'mouseReleased']) await send('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: 1 }); await sleep(500) }
      const open = async () => { for (let i = 0; i < 50; i++) { const r = await send('Page.navigate', { url: `http://127.0.0.1:${port}/` }); if (!r.errorText) break; await sleep(100) } await sleep(700) }
      const NOTICE = '/Closed December 24 to 26\\. ?The book drop stays open/', DISMISS = `find('button', /dismiss/i)`, ASK = `find('button', /ask a librarian/i)`
      await open()
      if (await run('return document.documentElement.scrollWidth > innerWidth + 1 || innerWidth > ' + (width + 1))) at('the page scrolls sideways')
      // A collapsed menu is fine: open it first.
      const toggle = await run(`const v = find('nav a,header a', /volunteer/i); if (seen(v)) return null; const b = [...document.querySelectorAll('header button, header summary, nav button')].find(seen); return b ? spot(b) : null`)
      if (toggle) await click(toggle)
      for (const link of ['hours', 'events', 'study rooms', 'library cards', 'volunteer with us'])
        if (!await run(`const e = find('nav a,header a', /${link}/i); if (!seen(e)) return false; e.scrollIntoView({ block: 'nearest', inline: 'nearest' }); return hit(e)`)) at(`the ${link} link cannot be reached`)
      if (!await run(`const a = find('nav a,header a', /volunteer/i), t = a && document.querySelector(new URL(a.href).hash || 'none'); return !!t && /two/i.test(words(t)) && /saturday/i.test(words(t))`)) at('the volunteer link does not lead to its section')
      if (toggle) { await open() }
      for (const place of ['0', 'document.body.scrollHeight']) {
        await run(`scrollTo({ top: ${place}, behavior: 'instant' })`); await sleep(150)
        if (!await run(`const e = smallest(${NOTICE}); if (!e) return false; const r = e.getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight + 1 && r.left >= 0 && r.right <= innerWidth + 1`)) at('the whole notice is not on screen')
        // Every line of the notice's words must be readable, not under another control.
        else if (!await run(`const e = smallest(${NOTICE}), range = document.createRange(); range.selectNodeContents(e); return [...range.getClientRects()].filter(r => r.width > 4).every(r => [.05, .5, .95].every(p => { const top = document.elementFromPoint(r.x + r.width * p, r.y + r.height / 2); return top && (e.contains(top) || top.contains(e)) }))`)) at('something covers the notice text')
        if (!await run(`return hit(${DISMISS})`)) at('Dismiss is covered or missing')
        if (!await run(`return hit(${ASK})`)) at('Ask a librarian is covered or missing')
      }
      const button = await run(`const e = ${DISMISS}; return seen(e) ? spot(e) : null`)
      if (button) {
        await click(button)
        if (await run(`return !!smallest(${NOTICE})`)) at('Dismiss does not remove the notice')
        // A later visit is a new tab, which has its own sessionStorage.
        sessionId = undefined
        const later = await send('Target.createTarget', { url: 'about:blank', browserContextId })
        ;({ sessionId } = await send('Target.attachToTarget', { targetId: later.targetId, flatten: true }))
        await send('Runtime.enable'); await send('Page.enable')
        await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: width < 500 })
        await open()
        if (await run(`return !!smallest(${NOTICE})`)) at('the notice comes back on the next visit')
      }
      const ask = await run(`const e = ${ASK}; return seen(e) ? spot(e) : null`)
      if (ask) { await click(ask); if (!await run(`return document.querySelector('dialog')?.open`)) at('Ask a librarian does not open') }
      for (const error of new Set(errors)) at(`error: ${error.split('\n')[0].slice(0, 160)}`)
      socket.close()
    }
  } finally {
    server.kill()
    try { process.kill(-chrome.pid, 'SIGKILL') } catch {}
    await sleep(300)
    fs.rmSync(home, { recursive: true, force: true, maxRetries: 5 })
  }
  if (wrong.length) { console.error(wrong.join('\n')); process.exit(1) }
}
main().catch(error => { console.error(error); process.exit(1) })
