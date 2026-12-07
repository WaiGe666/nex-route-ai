"""Chrome control for the relay agent (first phase: read-only).

Connects to an already-running Chrome through CDP (Chrome DevTools Protocol).
Start Chrome with the debugging port first, for example:

  chrome.exe --remote-debugging-port=9222 --user-data-dir=<install dir>\\chrome-profile

Environment variable RELAY_CHROME_CDP overrides the endpoint (default
http://127.0.0.1:9222).
"""
import base64
import json
import os
import socket
import subprocess
import time

from playwright.async_api import async_playwright

from shared.protocol.errors import ErrorCode, RelayError

DEFAULT_CDP = os.environ.get("RELAY_CHROME_CDP", "http://127.0.0.1:9222")
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_PROFILE = os.path.join(ROOT_DIR, "chrome-profile")


def _err(code: ErrorCode, message: str) -> RelayError:
    return RelayError(code, message)


class BrowserSession:
    """Lazy, long-lived CDP connection shared by every browser task."""

    def __init__(self, cdp_url: str = "") -> None:
        self.cdp_url = cdp_url or DEFAULT_CDP
        self._pw = None
        self._browser = None

    async def _ensure(self):
        if self._browser is not None:
            try:
                if self._browser.is_connected():
                    return self._browser
            except Exception:  # noqa: BLE001
                pass
            await self.close()
        try:
            self._pw = await async_playwright().start()
            self._browser = await self._pw.chromium.connect_over_cdp(self.cdp_url)
        except Exception as exc:  # noqa: BLE001
            await self.close()
            raise _err(
                ErrorCode.E_TOOL_DENIED,
                f"cannot connect to chrome at {self.cdp_url}; start chrome with "
                f"--remote-debugging-port=9222 first ({exc})",
            ) from exc
        return self._browser

    async def _pages(self):
        browser = await self._ensure()
        pages = []
        for ctx in browser.contexts:
            pages.extend(ctx.pages)
        if not pages:
            raise _err(ErrorCode.E_BAD_REQUEST, "no open tab")
        return pages

    def _page(self, pages, tab_id: str):
        try:
            index = int(str(tab_id).split(":")[0])
        except (TypeError, ValueError):
            index = 0
        if index < 0 or index >= len(pages):
            raise _err(ErrorCode.E_BAD_REQUEST, f"tab not found: {tab_id}")
        return pages[index]

    async def tabs(self) -> dict:
        pages = await self._pages()
        items = []
        for index, page in enumerate(pages):
            try:
                title = await page.title()
            except Exception:  # noqa: BLE001
                title = ""
            items.append({"tabId": str(index), "url": page.url, "title": title})
        return {"tabs": items}

    async def open(self, url: str) -> dict:
        browser = await self._ensure()
        context = browser.contexts[0] if browser.contexts else await browser.new_context()
        page = await context.new_page()
        try:
            await page.goto(url, timeout=30000, wait_until="domcontentloaded")
        except Exception as exc:  # noqa: BLE001
            raise _err(ErrorCode.E_TIMEOUT, f"navigate failed: {exc}") from exc
        return {"tabId": str(len(context.pages) - 1), "url": page.url, "title": await page.title()}

    async def navigate(self, tab_id: str, url: str) -> dict:
        pages = await self._pages()
        page = self._page(pages, tab_id)
        try:
            await page.goto(url, timeout=30000, wait_until="domcontentloaded")
        except Exception as exc:  # noqa: BLE001
            raise _err(ErrorCode.E_TIMEOUT, f"navigate failed: {exc}") from exc
        return {"tabId": str(tab_id), "url": page.url, "title": await page.title()}

    async def snapshot(self, tab_id: str) -> dict:
        pages = await self._pages()
        page = self._page(pages, tab_id)
        script = """
        () => {
          const out = [];
          const sel = 'a,button,input,textarea,select,[role=button],[onclick]';
          document.querySelectorAll(sel).forEach((el, i) => {
            if (out.length >= 120) return;
            const text = (el.innerText || el.value || el.placeholder || '').trim().slice(0, 80);
            if (!text && el.tagName !== 'INPUT') return;
            out.push({
              index: i,
              tag: el.tagName.toLowerCase(),
              text: text,
              id: el.id || '',
              name: el.getAttribute('name') || '',
              href: el.getAttribute('href') || ''
            });
          });
          return { title: document.title, url: location.href, elements: out };
        }
        """
        try:
            data = await page.evaluate(script)
        except Exception as exc:  # noqa: BLE001
            raise _err(ErrorCode.E_BAD_REQUEST, f"snapshot failed: {exc}") from exc
        return {"tabId": str(tab_id), **data}

    async def get_text(self, tab_id: str, selector: str = "body") -> dict:
        pages = await self._pages()
        page = self._page(pages, tab_id)
        try:
            text = await page.locator(selector).first.inner_text(timeout=5000)
        except Exception as exc:  # noqa: BLE001
            raise _err(ErrorCode.E_BAD_REQUEST, f"get_text failed: {exc}") from exc
        return {"tabId": str(tab_id), "selector": selector, "text": text[:20000], "truncated": len(text) > 20000}

    async def screenshot(self, tab_id: str, full_page: bool = False, quality: int = 60) -> dict:
        pages = await self._pages()
        page = self._page(pages, tab_id)
        try:
            raw = await page.screenshot(type="jpeg", quality=max(20, min(90, int(quality))), full_page=bool(full_page))
        except Exception as exc:  # noqa: BLE001
            raise _err(ErrorCode.E_BAD_REQUEST, f"screenshot failed: {exc}") from exc
        encoded = base64.b64encode(raw).decode("ascii")
        return {
            "tabId": str(tab_id),
            "format": "jpeg",
            "bytes": len(raw),
            "base64": encoded,
        }

    async def close_tab(self, tab_id: str) -> dict:
        pages = await self._pages()
        page = self._page(pages, tab_id)
        await page.close()
        return {"tabId": str(tab_id), "closed": True}

    async def close(self) -> None:
        try:
            if self._browser is not None:
                await self._browser.close()
        except Exception:  # noqa: BLE001
            pass
        self._browser = None
        try:
            if self._pw is not None:
                await self._pw.stop()
        except Exception:  # noqa: BLE001
            pass
        self._pw = None

    @staticmethod
    def _profile_default() -> str:
        base = DEFAULT_PROFILE
        for name in ("Default", "Profile 1", "Profile 2"):
            path = os.path.join(base, name)
            if os.path.isdir(path):
                return path
        return os.path.join(base, "Default")

    async def bookmarks(self) -> dict:
        path = os.path.join(self._profile_default(), "Bookmarks")
        if not os.path.exists(path):
            raise _err(ErrorCode.E_BAD_REQUEST, "Bookmarks file not found")
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        items = []

        def walk(node, folder):
            kind = node.get("type")
            if kind == "folder":
                for child in node.get("children", []):
                    walk(child, folder + [node.get("name", "")])
            elif kind == "url":
                items.append(
                    {"folder": "/".join(folder), "name": node.get("name", ""), "url": node.get("url", "")}
                )

        labels = {"bookmark_bar": "书签栏", "other": "其他书签", "synced": "移动设备书签"}
        roots = data.get("roots", {})
        for key, label in labels.items():
            if key in roots:
                for child in roots[key].get("children", []):
                    walk(child, [label])
        return {"count": len(items), "items": items[:200]}

    async def history(self, limit: int = 20) -> dict:
        import sqlite3
        from datetime import datetime, timedelta

        path = os.path.join(self._profile_default(), "History")
        if not os.path.exists(path):
            raise _err(ErrorCode.E_BAD_REQUEST, "History file not found")
        uri = f"file:{path}?mode=ro&immutable=1"
        try:
            conn = sqlite3.connect(uri, uri=True, timeout=5)
            try:
                rows = conn.execute(
                    "SELECT url, title, last_visit_time FROM urls ORDER BY last_visit_time DESC LIMIT ?",
                    (max(1, min(200, int(limit))),),
                ).fetchall()
            finally:
                conn.close()
        except Exception as exc:  # noqa: BLE001
            raise _err(ErrorCode.E_BAD_REQUEST, f"read history failed: {exc}") from exc
        epoch = datetime(1601, 1, 1)
        out = []
        for url, title, ts in rows:
            try:
                when = (epoch + timedelta(microseconds=int(ts))).strftime("%Y-%m-%d %H:%M:%S")
            except Exception:  # noqa: BLE001
                when = ""
            out.append({"url": url, "title": title or "", "lastVisit": when})
        return {"count": len(out), "items": out}

    async def handle(self, action: str, data: dict) -> dict:
        if action == "browser_tabs":
            return await self.tabs()
        if action == "browser_open":
            return await self.open(data.get("url", "about:blank"))
        if action == "browser_navigate":
            return await self.navigate(data.get("tabId", "0"), data.get("url", "about:blank"))
        if action == "browser_snapshot":
            return await self.snapshot(data.get("tabId", "0"))
        if action == "browser_get_text":
            return await self.get_text(data.get("tabId", "0"), data.get("selector", "body"))
        if action == "browser_screenshot":
            return await self.screenshot(
                data.get("tabId", "0"), data.get("fullPage", False), int(data.get("quality") or 60)
            )
        if action == "browser_close":
            return await self.close_tab(data.get("tabId", "0"))
        if action == "browser_bookmarks":
            return await self.bookmarks()
        if action == "browser_history":
            return await self.history(int(data.get("limit") or 20))
        raise _err(ErrorCode.E_BAD_REQUEST, f"unsupported browser action: {action}")


CHROME_CANDIDATES = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
)


def _port_open(host: str = "127.0.0.1", port: int = 9222) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except OSError:
        return False


def _find_chrome() -> str:
    for path in CHROME_CANDIDATES:
        if os.path.exists(path):
            return path
    local = os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe")
    return local if os.path.exists(local) else ""


def ensure_chrome(profile_dir: str = "", wait_seconds: float = 20.0) -> bool:
    """Start Chrome with the debugging port unless it already listens.

    Called on agent startup so browser_* tools work without a manual step.
    """
    if _port_open():
        return True
    chrome = _find_chrome()
    if not chrome:
        return False
    profile = profile_dir or os.environ.get("RELAY_CHROME_PROFILE") or DEFAULT_PROFILE
    try:
        os.makedirs(profile, exist_ok=True)
    except OSError:
        profile = os.path.join(os.environ.get("TEMP", r"C:\Windows\Temp"), "relay-chrome-profile")
        os.makedirs(profile, exist_ok=True)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        subprocess.Popen(
            [
                chrome,
                "--remote-debugging-port=9222",
                f"--user-data-dir={profile}",
                "--no-first-run",
                "--no-default-browser-check",
            ],
            creationflags=flags,
        )
    except OSError:
        return False
    deadline = time.time() + wait_seconds
    while time.time() < deadline:
        time.sleep(0.5)
        if _port_open():
            return True
    return False
