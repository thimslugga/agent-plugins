"""Capture or inspect a page inside the network namespace created by preview."""

import argparse
import ipaddress
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import time
from urllib.parse import urlsplit


def page_url(target):
    path = Path(target)
    if path.is_file():
        return path.resolve().as_uri()
    parsed = urlsplit(target)
    if parsed.scheme in {"http", "https"} and parsed.hostname:
        try:
            loopback = ipaddress.ip_address(parsed.hostname).is_loopback
        except ValueError:
            loopback = parsed.hostname == "localhost"
        if loopback:
            return target
    raise ValueError("Use a local file or a loopback URL with --serve.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["shot", "motion", "live"])
    parser.add_argument("target")
    parser.add_argument("--out", type=Path, default=Path(".impeccable/review"))
    parser.add_argument("--click", help="CSS selector that starts the motion")
    parser.add_argument("--region", help="CSS selector for the capture region")
    parser.add_argument(
        "--serve", nargs=argparse.REMAINDER, help="Local dev server command and arguments"
    )
    args = parser.parse_args()
    if any(name != "lo" for _, name in socket.if_nameindex()):
        parser.error("Run scripts/preview to isolate the browser and dev server.")
    url = page_url(args.target)
    if args.mode == "motion" and not args.click:
        parser.error("motion needs --click SELECTOR")
    from playwright.sync_api import sync_playwright

    server = None
    try:
        if args.serve:
            server = subprocess.Popen(args.serve, start_new_session=True)
            parsed = urlsplit(url)
            if parsed.hostname:
                deadline = time.monotonic() + 20
                while time.monotonic() < deadline:
                    if server.poll() is not None:
                        raise ValueError("The local dev server exited before the preview opened.")
                    try:
                        with socket.create_connection(
                            (
                                parsed.hostname,
                                parsed.port or (443 if parsed.scheme == "https" else 80),
                            ),
                            timeout=0.25,
                        ):
                            break
                    except OSError:
                        time.sleep(0.1)
                else:
                    raise ValueError("The local dev server did not start within 20 seconds.")
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                headless=args.mode != "live",
                executable_path=shutil.which("chromium") or shutil.which("google-chrome"),
                args=["--no-proxy-server", "--disable-background-networking"],
            )
            if args.mode == "live":
                page = browser.new_page()
                page.on(
                    "console",
                    lambda msg: (
                        print(msg.text, flush=True) if msg.text.startswith("Selected: ") else None
                    ),
                )
                page.add_init_script("""document.addEventListener('click', event => {
                  if (!event.altKey) return;
                  event.preventDefault(); event.stopImmediatePropagation();
                  const el = event.target.closest('*');
                  console.log('Selected: ' + el.outerHTML.slice(0, 500));
                }, true);""")
                page.goto(url)
                print(
                    "Alt-click an element to print its markup. Close the page to finish.",
                    flush=True,
                )
                while browser.is_connected() and not page.is_closed():
                    try:
                        page.wait_for_event("close", timeout=0)
                    except Exception:
                        if browser.is_connected() and not page.is_closed():
                            raise
            else:
                args.out.mkdir(parents=True, exist_ok=True)
                variants = (
                    [("desktop", 1440, 900), ("mobile", 390, 844)]
                    if args.mode == "shot"
                    else [("normal", 1280, 800), ("reduced", 1280, 800)]
                )
                for name, width, height in variants:
                    page = browser.new_page(
                        viewport={"width": width, "height": height},
                        reduced_motion="reduce" if name == "reduced" else "no-preference",
                    )
                    page.goto(url)
                    page.evaluate("document.fonts.ready")
                    region = page.locator(args.region) if args.region else page
                    if args.mode == "shot":
                        region.screenshot(path=args.out / f"{name}.png")
                    else:
                        region.screenshot(path=args.out / f"{name}-before.png")
                        page.locator(args.click).click()
                        start = time.monotonic()
                        samples = []
                        for label, delay in [
                            ("early", 0),
                            ("middle", 0.15),
                            ("late", 0.4),
                            ("settled", 1),
                        ]:
                            time.sleep(max(0, start + delay - time.monotonic()))
                            samples.append((label, round((time.monotonic() - start) * 1000)))
                            region.screenshot(path=args.out / f"{name}-{label}.png")
                        (args.out / f"{name}-timing.json").write_text(json.dumps(samples) + "\n")
                    page.close()
                print(args.out.resolve())
            browser.close()
    finally:
        if server is not None:
            try:
                os.killpg(server.pid, signal.SIGTERM)
                server.wait(timeout=3)
            except ProcessLookupError:
                pass
            except subprocess.TimeoutExpired:
                os.killpg(server.pid, signal.SIGKILL)
                server.wait()


if __name__ == "__main__":
    try:
        main()
    except (ImportError, OSError, ValueError) as exc:
        sys.exit(str(exc))
