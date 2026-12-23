"""See a page or a video the way its viewer will, and list what is visibly wrong.

    python look.py http://localhost:3000/settings page.html film.mp4

A page opens in a clean headless browser at phone and desktop width, signed in as nobody.
A video or GIF becomes one sheet of frames with their times. The script prints the image
paths, then problems a machine can find. Open the images yourself: it cannot judge design,
wording, motion or whether captions match speech.
Pages need Chrome or Chromium (or CHROME=/path); videos need ffmpeg.
Exit status: 0 nothing found, 1 problems listed, 2 could not look. Standard library only.
"""

from __future__ import annotations

import argparse
import atexit
import base64
import glob
import json
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit

WIDTHS = {"phone": (390, 844), "desktop": (1280, 800)}
MEDIA = {".mp4", ".webm", ".mov", ".mkv", ".gif", ".m4v", ".avi"}
SLICE, SLICES = 1600, 6  # taller images are shrunk until nobody can read them
PROBE = r"""(() => {
  const out = [], W = document.documentElement.clientWidth
  const name = e => { const t = (e.innerText || e.alt || e.getAttribute('aria-label') || '').trim().replace(/\s+/g, ' ').slice(0, 40)
    return e.tagName.toLowerCase() + (e.id ? '#' + e.id : e.classList[0] ? '.' + e.classList[0] : '') + (t ? ` "${t}"` : '') }
  const shown = e => { const r = e.getBoundingClientRect()
    return r.width > 1 && r.height > 1 && e.checkVisibility({opacityProperty: true, visibilityProperty: true}) }
  const all = [...document.body.querySelectorAll('*')].filter(shown)
  const list = (title, found) => { if (found.length) out.push(title + ': ' + found.slice(0, 4).map(name).join(', ') + (found.length > 4 ? ` and ${found.length - 4} more` : '')) }
  if (document.documentElement.scrollWidth > W + 1) {
    const wide = all.filter(e => e.getBoundingClientRect().right + scrollX > W + 1)
    out.push(`page scrolls sideways (${document.documentElement.scrollWidth}px wide in a ${W}px window)`)
    list('sticks out on the right', wide.filter(e => !wide.some(o => o !== e && e.contains(o))))
  }
  list('image did not load', [...document.images].filter(i => i.complete && !i.naturalWidth && i.getAttribute('src')))
  // Partly outside a box that hides the rest. Wholly outside is a closed drawer or a next slide.
  const cut = e => {
    let box
    if (e.matches('button,input,select,textarea')) box = e.getBoundingClientRect()
    else { const range = document.createRange(), rects = []
      for (const n of e.childNodes) if (n.nodeType === 3 && n.data.trim()) { range.selectNodeContents(n); rects.push(...range.getClientRects()) }
      if (!rects.length) return false
      box = {left: Math.min(...rects.map(r => r.left)), right: Math.max(...rects.map(r => r.right)),
             top: Math.min(...rects.map(r => r.top)), bottom: Math.max(...rects.map(r => r.bottom))} }
    let sideways = true, down = true  // false once a box can be scrolled that way
    for (let o = e; o; ) {
      const s = getComputedStyle(o), root = o === document.body || o === document.documentElement
      if (s.textOverflow === 'ellipsis' || s.webkitLineClamp !== 'none' || o.ariaHidden === 'true' || o.getAnimations().length) return false
      const r = root ? {left: 0, right: W, top: -1e9, bottom: 1e9} : o.getBoundingClientRect()
      const x = sideways && /hidden|clip/.test(s.overflowX), y = down && !root && /hidden|clip/.test(s.overflowY)
      if (x && (box.right <= r.left || box.left >= r.right) || y && (box.bottom <= r.top || box.top >= r.bottom)) return false
      if (x && (box.right > r.right + 3 || box.left < r.left - 3) || y && (box.bottom > r.bottom + 5 || box.top < r.top - 5)) return true
      if (s.position === 'fixed') return false
      sideways &&= !/auto|scroll/.test(s.overflowX); down &&= !/auto|scroll/.test(s.overflowY)
      o = s.position === 'absolute' ? o.offsetParent : o.parentElement
    }
    return false }
  list('text or control is cut off', all.filter(cut))
  const before = [document.scrollingElement, ...all].map(e => [e, e.scrollLeft, e.scrollTop])
  const fading = e => { for (; e; e = e.parentElement) { const o = +getComputedStyle(e).opacity; if (o > 0 && o < 0.99) return true } }
  list('something covers', all.filter(e => e.matches('a[href],button,input,select,textarea') && !e.disabled).slice(0, 300).filter(e => {
    if (getComputedStyle(e).pointerEvents === 'none') return false
    e.scrollIntoView({block: 'center', inline: 'nearest', behavior: 'instant'})
    const r = e.getClientRects()[0]; if (!r) return false
    // A small button on a large clickable card is fine, so count how much is covered.
    const spots = [.1, .5, .9].flatMap(i => [.1, .5, .9].map(j => [r.x + r.width * i, r.y + r.height * j]))
      .filter(([x, y]) => x >= 0 && y >= 0 && x < W && y < innerHeight)
    const covered = spots.filter(([x, y]) => { const top = document.elementFromPoint(x, y)
      return top && !e.contains(top) && !top.contains(e) && !fading(top) && ![...(e.labels || [])].some(l => l.contains(top)) })
    return covered.length * 3 > spots.length }))
  for (const [e, x, y] of before) if (e.scrollLeft !== x || e.scrollTop !== y) e.scrollTo({left: x, top: y, behavior: 'instant'})
  const drawn = all.some(e => e.shadowRoot || e.matches('img,svg,canvas,video,iframe,input,button'))
  if (!document.body.innerText.trim() && !drawn) out.push('page is blank')
  // Some apps scroll a box inside the window. A taller window shows all of it.
  const hidden = document.documentElement.scrollHeight > innerHeight + 50 ? 0 : Math.max(0, ...all.filter(e => /auto|scroll/.test(getComputedStyle(e).overflowY) && e.clientHeight > innerHeight / 2)
    .map(e => e.scrollHeight - e.clientHeight))
  return {problems: out, hidden, width: W, title: document.title, url: location.href,
          height: Math.max(document.documentElement.scrollHeight, innerHeight)}
})()"""

# Visitors scroll, and some content loads or appears only then.
SCROLL = r"""(async () => {
  const box = [...document.querySelectorAll('body *')].filter(e => /auto|scroll/.test(getComputedStyle(e).overflowY) &&
    e.clientHeight > innerHeight / 2 && e.scrollHeight > e.clientHeight + 1)[0]
  for (let y = 0, n = 0; box && y < box.scrollHeight && n < 40; y += innerHeight * 0.7, n++) {
    box.scrollTo({top: y, behavior: 'instant'}); await new Promise(done => setTimeout(done, 120)) }
  box?.scrollTo({top: 0, behavior: 'instant'})
  for (let y = 0, n = 0; y < document.documentElement.scrollHeight && n < 40; y += innerHeight * 0.7, n++) {
    scrollTo({top: y, behavior: 'instant'}); await new Promise(done => setTimeout(done, 120)) }
  scrollTo({top: 0, behavior: 'instant'}); await new Promise(done => setTimeout(done, 600))
})()"""


class CannotLook(Exception):
    pass


def find_browser() -> str:
    if os.environ.get("CHROME"):
        return os.environ["CHROME"]
    for name in ("google-chrome-stable", "google-chrome", "chromium", "chromium-browser", "brave"):
        if found := shutil.which(name):
            return found
    cache = os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or "~/.cache/ms-playwright"
    found = glob.glob(os.path.expanduser(f"{cache}/chromium-*/chrome-linux*/chrome"))
    found += glob.glob("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    if found:
        return max(found, key=lambda path: int((re.findall(r"chromium-(\d+)", path) or [0])[0]))
    raise CannotLook("no Chrome or Chromium found; set CHROME, or run `npx playwright install chromium`")


class Browser:
    """Chrome over its debugging pipe, which needs no port and no library."""

    def __init__(self, sandbox: bool) -> None:
        self.process = None
        self.home = tempfile.mkdtemp(prefix="look-profile-")
        atexit.register(self.close)  # also when stopped halfway through starting
        to_read, self.write = os.pipe()
        self.read, to_write = os.pipe()

        def pipes() -> None:
            a, b = os.dup(to_read), os.dup(to_write)
            os.dup2(a, 3)
            os.dup2(b, 4)

        command = [find_browser(), "--headless=new", "--remote-debugging-pipe", "--no-first-run",
                   "--disable-gpu", "--disable-dev-shm-usage", "--hide-scrollbars",
                   "--mute-audio", f"--user-data-dir={self.home}", "about:blank"]
        if not sandbox:
            command.insert(1, "--no-sandbox")
        try:
            self.process = subprocess.Popen(
                command, preexec_fn=pipes, close_fds=False, start_new_session=True,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as error:
            self.close()
            raise CannotLook(f"could not start the browser: {error}") from error
        finally:
            os.close(to_read)
            os.close(to_write)
        self.count, self.buffer, self.events = 0, b"", []

    def receive(self, seconds: float) -> dict | None:
        deadline = time.monotonic() + seconds
        while b"\0" not in self.buffer:
            ready, _, _ = select.select([self.read], [], [], max(0, deadline - time.monotonic()))
            if not ready:
                return None
            data = os.read(self.read, 1 << 20)
            if not data:
                raise CannotLook("the browser stopped")
            self.buffer += data
        message, self.buffer = self.buffer.split(b"\0", 1)
        return json.loads(message)

    def call(self, method: str, session: str | None = None, **params) -> dict:
        self.count += 1
        number = self.count
        message = {"id": number, "method": method, "params": params}
        if session:
            message["sessionId"] = session
        try:
            os.write(self.write, json.dumps(message).encode() + b"\0")
        except BrokenPipeError as error:
            raise CannotLook("the browser stopped") from error
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            reply = self.receive(deadline - time.monotonic())
            if reply is None:
                break
            if reply.get("id") == number:
                if "error" in reply:
                    raise CannotLook(f"{method}: {reply['error'].get('message')}")
                return reply["result"]
            self.events.append(reply)
        raise CannotLook(f"the page did not answer within 30 seconds ({method})")

    def close(self) -> None:
        atexit.unregister(self.close)
        if self.process:
            try:
                os.killpg(self.process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            self.process.wait()
            os.close(self.read)
            os.close(self.write)
        for _ in range(30):  # a dying helper process can still write a file or two
            shutil.rmtree(self.home, ignore_errors=True)
            if not os.path.exists(self.home):
                break
            time.sleep(0.1)


def settle(browser: Browser, wait: float) -> list[dict]:
    """Collect events until the page has loaded and its requests have been quiet for a second."""
    end, quiet, loaded, open_requests, events = time.monotonic() + wait, time.monotonic(), False, set(), []
    while time.monotonic() < end:
        event = browser.events.pop(0) if browser.events else browser.receive(0.2)
        if event is None:
            if loaded and time.monotonic() - quiet > (1 if not open_requests else 4):
                break
            continue
        events.append(event)
        method, params = event.get("method"), event.get("params", {})
        loaded = loaded or method == "Page.loadEventFired"
        if method == "Network.requestWillBeSent":
            open_requests.add(params["requestId"])
            quiet = time.monotonic()
        elif method in ("Network.loadingFinished", "Network.loadingFailed"):
            open_requests.discard(params["requestId"])
            quiet = time.monotonic()
    if not loaded:
        events.append({"method": "look.slow"})
    return events


def problems_in(events: list[dict], wait: float) -> list[str]:
    found, urls = [], {}
    for event in events:
        method, params = event.get("method"), event.get("params", {})
        if method == "look.slow":
            found.append(f"page was still loading after {wait:g} seconds")
        elif method == "Network.requestWillBeSent":
            urls[params["requestId"]] = params["request"]["url"][:140]
        elif method == "Network.responseReceived" and params["response"]["status"] >= 400:
            if not params["response"]["url"].endswith("/favicon.ico"):
                found.append(f"HTTP {params['response']['status']}: {params['response']['url'][:140]}")
        elif method == "Network.loadingFailed" and not params.get("canceled"):
            why = params.get("blockedReason") or params.get("errorText")
            found.append(f"request failed ({why}): {urls.get(params['requestId'], '?')}")
        elif method == "Runtime.exceptionThrown":
            detail = params["exceptionDetails"]
            text = detail.get("exception", {}).get("description") or detail.get("text", "")
            found.append("script error: " + text.splitlines()[0][:200])
        elif method == "Runtime.consoleAPICalled" and params["type"] == "error":
            text = " ".join(str(a.get("value", a.get("description", ""))) for a in params["args"])
            found.append("console error: " + " ".join(text.split())[:200])
        elif method == "Log.entryAdded" and params["entry"]["level"] == "error":
            if params["entry"].get("source") != "network":
                found.append("browser error: " + params["entry"]["text"][:200])
    return found


def open_browser(trusted: bool) -> Browser:
    """Some machines forbid the browser's sandbox. Do without it only for pages we trust."""
    browser = Browser(sandbox=True)
    try:
        browser.call("Browser.getVersion")
        return browser
    except CannotLook:
        browser.close()
    if not trusted:
        raise CannotLook("this machine blocks the browser's sandbox; add --no-sandbox if you trust this site")
    return Browser(sandbox=False)


def look_at_page(browser: Browser, url: str, out: Path, stem: str, wait: float) -> int:
    count = 0
    for name, (width, height) in WIDTHS.items():
        target = browser.call("Target.createTarget", url="about:blank")["targetId"]
        tab = browser.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
        for domain in ("Page", "Network", "Runtime", "Log"):
            browser.call(f"{domain}.enable", tab)
        size = {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": name == "phone"}
        browser.call("Emulation.setDeviceMetricsOverride", tab, **size)
        browser.events.clear()
        failed = browser.call("Page.navigate", tab, url=url).get("errorText")
        if failed:
            raise CannotLook(f"{url}: {failed}")
        events = settle(browser, wait)
        browser.call("Runtime.evaluate", tab, expression=SCROLL, awaitPromise=True)
        found = problems_in(events + browser.events, wait)
        reply = browser.call("Runtime.evaluate", tab, expression=PROBE, returnByValue=True)
        if "exceptionDetails" in reply:
            raise CannotLook(f"could not inspect {url}: {reply['exceptionDetails'].get('text')}")
        page = reply["result"]["value"]
        if page["width"] > width:
            found.append(f"no phone layout: the page is drawn {page['width']}px wide and shrunk (viewport tag missing?)")
        found += page["problems"]
        if page["hidden"]:
            size["height"] = min(height + page["hidden"], SLICE * SLICES)
            browser.call("Emulation.setDeviceMetricsOverride", tab, **size)
            time.sleep(0.5)
            page["height"] = max(page["height"], height + page["hidden"])
        images, top = [], 0
        while top < page["height"] and len(images) < SLICES:
            tall = min(SLICE, page["height"] - top)
            # Go there first: pinned and scroll-driven parts are empty when seen from the top.
            browser.call("Runtime.evaluate", tab, expression=f"scrollTo({{top: {top}, behavior: 'instant'}})")
            time.sleep(0.4 if top else 0)
            shot = browser.call("Page.captureScreenshot", tab, format="png", captureBeyondViewport=True,
                                clip={"x": 0, "y": top, "width": page["width"], "height": tall, "scale": 1})
            images.append(out / f"{stem}-{name}-{len(images) + 1}.png")
            images[-1].write_bytes(base64.b64decode(shot["data"]))
            top += tall
        browser.call("Target.closeTarget", targetId=target)
        print(f"{name} {width}px: " + " ".join(map(str, images)))
        print(f"  opened {page['url']} titled \"{page['title']}\"")
        if top < page["height"]:
            print(f"  only the top {top}px of {page['height']}px is in the images")
        for problem in dict.fromkeys(found):
            print(f"  ! {problem}")
        count += len(dict.fromkeys(found))
    return count


def run_tool(*command: str) -> str:
    done = subprocess.run(command, capture_output=True, text=True, errors="replace",
                          stdin=subprocess.DEVNULL)
    if done.returncode:
        raise CannotLook(f"{command[0]}: {(done.stderr.strip().splitlines() or ['failed'])[-1]}")
    return done.stdout + done.stderr


def look_at_video(path: Path, out: Path, stem: str) -> int:
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        raise CannotLook("videos need ffmpeg and ffprobe")
    info = json.loads(run_tool("ffprobe", "-v", "quiet", "-of", "json", "-show_streams", "-show_format", str(path)))
    streams = {s["codec_type"]: s for s in reversed(info["streams"])}
    if "video" not in streams:
        raise CannotLook(f"{path} has no picture")
    video, sound = streams["video"], streams.get("audio")
    length = float(info["format"].get("duration") or 0)
    if not length:
        raise CannotLook(f"{path} has no length, so it may be cut short")
    source = str(path.resolve())
    report = run_tool("ffmpeg", "-hide_banner", "-nostats", "-i", source, "-map", "0:v:0", "-vf",
                      "blackdetect=d=0.4:pix_th=0.06,freezedetect=n=-60dB:d=3,cropdetect=limit=20:round=2:reset=0",
                      "-f", "null", "-")
    found = [f"black picture from {float(a):.1f}s to {float(b):.1f}s"
             for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", report)]
    ends = re.findall(r"freeze_end: ([\d.]+)", report)
    for index, start in enumerate(re.findall(r"freeze_start: ([\d.]+)", report)):
        end = float(ends[index]) if index < len(ends) else length
        found.append(f"picture does not move from {float(start):.1f}s to {end:.1f}s")
    width, height = int(video["width"]), int(video["height"])
    if any(abs(int(d.get("rotation", 0))) % 180 == 90 for d in video.get("side_data_list", [])):
        width, height = height, width
    if crops := re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", report):
        w, h, _, _ = map(int, crops[-1])
        if 0 < w < width * 0.97 or 0 < h < height * 0.97:
            found.append(f"dark bars around the picture: it fills {w}x{h} of {width}x{height}")
    if sound:
        heard = run_tool("ffmpeg", "-hide_banner", "-nostats", "-i", source, "-map", "0:a:0", "-af",
                         "silencedetect=n=-50dB:d=2,volumedetect", "-f", "null", "-")
        stops = re.findall(r"silence_end: ([\d.]+)", heard)
        for index, start in enumerate(re.findall(r"silence_start: (-?[\d.]+)", heard)):
            end = float(stops[index]) if index < len(stops) else length
            found.append(f"no sound from {max(0, float(start)):.1f}s to {end:.1f}s")
        peak = re.search(r"max_volume: (-?[\d.]+) dB", heard)
        if peak and float(peak[1]) >= -0.1:
            found.append("sound reaches full volume and may crackle")
        parts = [float(s["duration"]) for s in (video, sound) if s.get("duration")]
        if len(parts) == 2 and abs(parts[0] - parts[1]) > 0.5:
            found.append(f"picture lasts {parts[0]:.1f}s but sound lasts {parts[1]:.1f}s")
    sheet = out / f"{stem}-frames.png"
    with tempfile.TemporaryDirectory(prefix="look-frames-") as folder:
        picture = float(video.get("duration") or length)
        top, _, bottom = (video.get("avg_frame_rate") or "0/1").partition("/")
        last = max(0, picture - (1.5 * int(bottom or 1) / int(top) if int(top) else 0.15))
        times = []
        for second in dict.fromkeys(round(last * i / 11, 3) for i in range(12)):
            frame = Path(folder, f"{len(times):02d}.png")
            run_tool("ffmpeg", "-v", "error", "-ss", str(second), "-i", source, "-frames:v", "1",
                     "-vf", "scale=480:-2", "-y", str(frame))
            if frame.exists():
                times.append(second)
        if not times:
            raise CannotLook(f"no picture could be read from {path}")
        run_tool("ffmpeg", "-v", "error", "-i", f"{folder}/%02d.png", "-vf", "tile=3x4:padding=6:color=gray",
                 "-frames:v", "1", "-y", str(sheet))
    print(f"frames: {sheet}")
    print(f"  {length:.1f}s, {width}x{height}, {video.get('avg_frame_rate')} frames/s, "
          f"{'with' if sound else 'no'} sound")
    print("  left to right, top to bottom: " + ", ".join(f"{t:.1f}s" for t in times))
    for problem in found:
        print(f"  ! {problem}")
    return len(found)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", nargs="+", help="URL, HTML file, video or GIF")
    parser.add_argument("--out", type=Path, help="folder for the images (default: a new temporary one)")
    parser.add_argument("--wait", type=float, default=20, help="most seconds to let a page load")
    parser.add_argument("--no-sandbox", action="store_true",
                        help="open a site you trust on a machine that blocks the browser's sandbox")
    args = parser.parse_args()
    out = args.out or Path(tempfile.mkdtemp(prefix="look-"))
    out.mkdir(parents=True, exist_ok=True)
    count, broken = 0, False
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))  # so the browser and its profile go too
    for number, target in enumerate(args.target, 1):
        remote = re.match(r"https?://", target)
        path = Path(unquote(urlsplit(target).path) if target.startswith("file://") else target)
        stem = f"{number}-" + (re.sub(r"\W+", "-", urlsplit(target).path if remote else path.stem).strip("-")[:40] or "home")
        print(f"== {target}")
        try:
            if not remote and not path.is_file():
                raise CannotLook("no such file; a URL needs http:// or https://")
            if not remote and path.suffix.lower() in MEDIA:
                count += look_at_video(path, out, stem)
                continue
            url = target if remote else path.resolve().as_uri()
            trusted = (args.no_sandbox or not remote
                       or urlsplit(target).hostname in ("localhost", "127.0.0.1", "::1"))
            browser = open_browser(trusted)
            try:
                count += look_at_page(browser, url, out, stem, args.wait)
            finally:
                browser.close()
        except CannotLook as error:
            print(f"  could not look: {error}")
            broken = True
    if count:
        print("Fix what your change caused. Report older problems instead of adding them to it.")
    print("Now open each image and compare it with what was asked for.")
    return 2 if broken else 1 if count else 0


if __name__ == "__main__":
    sys.exit(main())
