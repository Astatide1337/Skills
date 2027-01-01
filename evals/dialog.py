"""Optional headed eval. Run each engine in a fresh agent-screen --web."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from playwright.sync_api import expect, sync_playwright

CASE = Path(__file__).resolve().parent / "cases/modal-keyboard-trap"


def exercise(page, url, touch):
    page.goto(url)
    page.context.set_offline(True)
    trigger = page.get_by_role("button", name="Edit shipping address")
    dialog = page.get_by_role("dialog", name="Shipping address")
    city = page.get_by_label("City")
    if touch:
        trigger.tap()
    else:
        page.keyboard.press("Tab")
        expect(trigger).to_be_focused()
        page.keyboard.press("Enter")
    expect(dialog).to_be_visible()
    expect(city).to_be_focused()
    if page.evaluate("document.documentElement.scrollWidth > innerWidth"):
        raise AssertionError("overflow")
    city.fill("Newark")
    page.keyboard.press("Escape")
    expect(dialog).to_be_hidden()
    expect(trigger).to_be_focused()
    trigger.tap() if touch else trigger.click()
    expect(dialog).to_be_visible()
    close = dialog.get_by_role("button", name="Close")
    close.tap() if touch else close.click()
    expect(dialog).to_be_hidden()
    expect(trigger).to_be_focused()


def check(browser, patch, touch, overflow=False):
    with tempfile.TemporaryDirectory() as folder:
        index = Path(folder) / "index.html"
        shutil.copy(CASE / "repo/index.html", index)
        subprocess.run(["patch", "-s", "-p1", "-i", patch], cwd=folder, check=True)
        if overflow:
            with index.open("a") as f:
                f.write("<style>@media(max-width:420px){body{min-width:900px}}</style>")
        context = browser.new_context(viewport={"width": 390 if touch else 1280, "height": 844},
                                      has_touch=touch)
        try:
            exercise(context.new_page(), index.as_uri(), touch)
        finally:
            context.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", choices=["chrome", "firefox", "webkit"])
    name = parser.parse_args().engine
    expect.set_options(timeout=1200)
    with sync_playwright() as p:
        browser = (p.chromium.launch(channel="chrome", headless=False) if name == "chrome"
                   else getattr(p, name).launch(headless=False))
        print(name, browser.version, os.environ["DISPLAY"], flush=True)
        reference = CASE / "reference.patch"
        for patch in [reference, *sorted((CASE / "alternatives").glob("*.patch"))]:
            for touch in (False, True):
                check(browser, patch, touch)
                print("accepted", patch.name, touch, flush=True)
        for patch in [*sorted((CASE / "defects").glob("*.patch")), reference]:
            try:
                check(browser, patch, True, overflow=patch == reference)
            except AssertionError as error:
                expected = {reference.name: "overflow", "aria-only.patch": "focused",
                            "no-escape.patch": "hidden"}
                if expected[patch.name] not in str(error).splitlines()[0]:
                    raise
                print("rejected", "narrow overflow" if patch == reference else patch.name, str(error).splitlines()[0])
            else:
                raise RuntimeError(f"missed defect in {patch}")
        browser.close()
