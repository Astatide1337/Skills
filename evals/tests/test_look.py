import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills/follow-instructions/scripts/look.py"
PHONE = '<!doctype html><meta name=viewport content="width=device-width"><title>T</title>'
HAS_BROWSER = any(map(shutil.which, ("google-chrome-stable", "google-chrome", "chromium")))


def problems(output: str) -> dict[str, list[str]]:
    """Problems by view: phone, desktop or frames."""
    found, view = {}, ""
    for line in output.splitlines():
        if match := re.match(r"(phone|desktop|frames)\b.*:", line):
            view = match[1]
            found[view] = []
        elif line.startswith("  ! "):
            found[view].append(line[4:])
    return found


class LookTests(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def look(self, *targets: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, SCRIPT, *targets, "--out", self.folder / "out"],
            cwd=self.folder, capture_output=True, text=True, timeout=100)

    def test_a_missing_file_is_not_reported_as_fine(self) -> None:
        done = self.look("nothing.html")
        self.assertEqual(done.returncode, 2, done.stdout)
        self.assertIn("could not look", done.stdout)


DRAWER = ("<h1>Main heading</h1><div style='position:relative;overflow:hidden;height:300px'>"
          "<div style='position:absolute;inset:0;transform:translateX(100%);background:#f00'>{}</div></div>")
PAGES = {
    "good": "<h1>Hello</h1><label><input type=checkbox> Agree</label><a href=#x><b>Go</b></a>"
            "<p style='width:60px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis'>shortened on purpose</p>"
            "<div style='position:relative;height:200px'><a href=#y style='position:absolute;inset:0'>Card</a>"
            "<button style='position:absolute;top:80px;left:45%'>More</button></div>"
            "<div style='height:3000px'>tall</div>",
    "bad": "<table style='width:600px'><tr><td>a<td id=far>b</table>"
           "<p style='width:60px;height:20px;overflow:hidden'>far too long to fit in here</p>"
           "<img src=gone.png><div style='position:relative'><button>Save</button>"
           "<div style='position:absolute;inset:0;background:red'></div></div>"
           "<script>console.error('told you'); missing()</script>",
    "cut": "<style>html,body{overflow-x:hidden}</style><p id=line style='white-space:nowrap'>" + "word " * 30 + "</p>"
           "<div style='height:30px;overflow:hidden'><p id=low>" + "many words " * 60 + "</p></div>"
           "<div style='width:150px;overflow:hidden'><button id=wide style='width:300px'>Pay</button></div>",
    "drawer": DRAWER.format("<a href=#menu>Menu</a>"),
    "no-drawer": DRAWER.format(""),
    "box": "<style>html,body{height:100%;margin:0;overflow:hidden}main{height:100%;overflow:auto}</style>"
           "<main><div style='height:3000px'>top</div>end</main>",
    "pinned": "<style>body{margin:0}</style><div style='height:6000px'>"
              "<div style='position:sticky;top:0;height:700px;background:repeating-linear-gradient(45deg,red 0 9px,blue 9px 18px)'></div></div>",
    "component": "<x-a></x-a><script>customElements.define('x-a', class extends HTMLElement { connectedCallback() {"
                 "this.attachShadow({mode: 'open'}).innerHTML = '<h1>Hi</h1>'; this.style.display = 'block' }})</script>",
    "late": "<div style='height:3000px'></div><p id=late>.</p><script>new IntersectionObserver(seen => {"
            "if (seen[0].isIntersecting) late.outerHTML = '<img src=late.png>' }).observe(late)</script>",
}


@unittest.skipUnless(HAS_BROWSER, "needs Chrome or Chromium")
class PageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.folder = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        for name, body in PAGES.items():
            (cls.folder / f"{name}.html").write_text(PHONE + body)
        (cls.folder / "blank.html").write_text("<!doctype html><title>x</title><div id=root></div>")

        def look(name: str) -> subprocess.CompletedProcess:
            page = f"{name}.html"
            if name == "good":
                page = (cls.folder / page).as_uri()  # agents pass both forms
            return subprocess.run([sys.executable, SCRIPT, page, "--out", f"out-{name}"],
                                  cwd=cls.folder, capture_output=True, text=True, timeout=200)

        names = [*PAGES, "blank"]
        with ThreadPoolExecutor(3) as pool:
            cls.done = dict(zip(names, pool.map(look, names)))
        cls.found = {name: problems(done.stdout) for name, done in cls.done.items()}

    def picture(self, page: str, view: str) -> Path:
        return self.folder / f"out-{page}/1-{page}-{view}.png"

    def test_a_good_page_has_no_problems_and_readable_pictures(self) -> None:
        self.assertEqual((self.done["good"].returncode, self.found["good"]), (0, {"phone": [], "desktop": []}))
        for path in (self.folder / "out-good").iterdir():
            width, height = (int.from_bytes(path.read_bytes()[i:i + 4], "big") for i in (16, 20))
            self.assertLessEqual(height, 1600, path)
            self.assertIn(width, (390, 1280), path)
        self.assertTrue(self.picture("good", "phone-2").exists())

    def test_what_a_visitor_would_notice_is_listed(self) -> None:
        self.assertEqual(self.done["bad"].returncode, 1)
        for view in ("phone", "desktop"):
            text = "\n".join(self.found["bad"][view])
            for part in ("text or control is cut off: p", "image did not load: img", 'something covers: button "Save"',
                         "console error: told you", "script error: ReferenceError"):
                self.assertIn(part, text)
            self.assertEqual("page scrolls sideways" in text and "td#far" in text, view == "phone")

    def test_a_blank_page_and_a_page_without_phone_layout(self) -> None:
        self.assertIn("page is blank", self.found["blank"]["desktop"])
        self.assertIn("no phone layout", "\n".join(self.found["blank"]["phone"]))

    def test_cut_off_by_a_box_further_out(self) -> None:
        for name in ("p#line", "p#low", "button#wide"):
            self.assertIn(name, "\n".join(self.found["cut"]["phone"]))

    def test_looking_does_not_open_drawers_or_move_slides(self) -> None:
        self.assertEqual(self.found["drawer"]["phone"], [])
        self.assertEqual(self.picture("drawer", "phone-1").read_bytes(), self.picture("no-drawer", "phone-1").read_bytes())

    def test_a_page_that_scrolls_in_a_box_is_pictured_whole(self) -> None:
        self.assertTrue(self.picture("box", "phone-2").exists())

    def test_a_pinned_part_is_in_every_picture_it_covers(self) -> None:
        # An empty picture compresses to almost nothing; the striped one does not.
        self.assertGreater(self.picture("pinned", "phone-2").stat().st_size, 10_000)

    def test_web_components_are_not_blank(self) -> None:
        self.assertEqual(self.found["component"]["phone"], [])

    def test_content_that_appears_on_scroll_is_looked_at(self) -> None:
        self.assertIn("image did not load: img", self.found["late"]["phone"])

    def test_stopping_it_leaves_nothing_behind(self) -> None:
        temporary = self.folder / "t"
        temporary.mkdir()
        running = subprocess.Popen([sys.executable, SCRIPT, "good.html"], cwd=self.folder, stdout=subprocess.DEVNULL,
                                   env={**os.environ, "TMPDIR": str(temporary)})
        for _ in range(200):
            if list(temporary.glob("look-profile-*/Default")):
                break
            time.sleep(0.05)
        running.terminate()
        self.assertEqual(running.wait(20), 143)
        self.assertEqual(list(temporary.glob("look-profile-*")), [])


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class VideoTests(LookTests):
    def film(self, *arguments: str) -> dict[str, list[str]]:
        subprocess.run(["ffmpeg", "-v", "error", *arguments, "f.mp4"], cwd=self.folder, check=True)
        done = self.look("f.mp4")
        self.assertTrue((self.folder / "out/1-f-frames.png").stat().st_size, done.stdout)
        return problems(done.stdout)

    def test_a_good_video_has_no_problems(self) -> None:
        self.assertEqual(self.film(
            "-f", "lavfi", "-i", "testsrc=s=320x240:d=4", "-f", "lavfi", "-i", "sine=d=4"), {"frames": []})

    def test_black_frozen_silent_and_boxed_parts_are_listed(self) -> None:
        text = "\n".join(self.film(
            "-f", "lavfi", "-i", "color=black:s=320x240:d=2:r=25",
            "-f", "lavfi", "-i", "testsrc=s=320x240:d=1:r=25", "-f", "lavfi", "-i", "sine=d=2",
            "-filter_complex", "[1]tpad=stop_mode=clone:stop_duration=4[t];[0][t]concat=n=2,pad=320:320:0:40[v];"
            "[2]apad=pad_dur=3[a]", "-map", "[v]", "-map", "[a]")["frames"])
        for part in ("black picture from 0.0s to 2.0s", "picture does not move from", "no sound from 2.0s",
                     "fills 320x240 of 320x320", "sound lasts 5.0s"):
            self.assertIn(part, text)

    def test_a_turned_phone_video_has_no_bars(self) -> None:
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=640x360:d=3", "land.mp4"], cwd=self.folder, check=True)
        self.assertEqual(self.film("-display_rotation", "90", "-i", "land.mp4", "-c", "copy"), {"frames": []})

    def test_every_listed_time_has_a_picture(self) -> None:
        self.film("-f", "lavfi", "-i", "testsrc=s=480x360:d=5:r=1")
        times = re.search(r"top to bottom: (.*)", self.look("f.mp4").stdout)[1].split(", ")
        sheet = (self.folder / "out/1-f-frames.png").read_bytes()
        rows = (int.from_bytes(sheet[20:24], "big") + 6) // 366
        self.assertEqual((len(times), rows), (12, 4))


if __name__ == "__main__":
    unittest.main()
