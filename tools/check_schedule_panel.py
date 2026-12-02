"""Run the actual scheduler frontend against a simulated Home Assistant."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from shutil import which
from threading import Thread

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]


def main():
    handler = partial(SimpleHTTPRequestHandler, directory=ROOT)
    browser_path = which("google-chrome") or which("chromium")
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(executable_path=browser_path)
                try:
                    for width, height in ((1280, 900), (390, 844)):
                        page = browser.new_page(viewport={"width": width, "height": height})
                        page.goto(f"http://127.0.0.1:{server.server_port}/tests/schedule_panel_browser.html")
                        result = page.locator("#result[data-status]")
                        result.wait_for(timeout=60_000)
                        if result.get_attribute("data-status") != "passed":
                            raise SystemExit(result.inner_text())
                        print(f"{width}px: {result.inner_text()}")
                        page.close()
                finally:
                    browser.close()
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
