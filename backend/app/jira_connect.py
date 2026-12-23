"""以 Windows 目前使用者授權本機 Jira，回呼只綁定 loopback。"""

import argparse
import getpass
import secrets
import time
import webbrowser
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

import httpx

from . import jira_oauth as oauth
from .db import DEMO, env

BIND = ("127.0.0.1", 5962)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        # URL 內可能有一次性授權碼。
        pass

    def reply(self, status, message="", location=None, cookie=None):
        body = message.encode()
        self.send_response(status)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if location:
            self.send_header("Location", location)
        if cookie is not None:
            self.send_header(
                "Set-Cookie",
                f"jira_session={cookie}; Path=/jira/callback; "
                f"Max-Age={900 if cookie else 0}; HttpOnly; SameSite=Lax",
            )
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") != "127.0.0.1:5962":
            return self.reply(403)
        url = urlsplit(self.path)
        if self.server.begin and self.path == self.server.begin:
            self.server.begin = None
            location, cookie = oauth.start()
            return self.reply(303, location=location, cookie=cookie)
        if url.path == "/jira/callback" and not self.server.finished:
            try:
                fields = parse_qs(url.query, max_num_fields=10)
                (state,) = fields.get("state", [])
                (code,) = fields.get("code", [""])
                jar = SimpleCookie(self.headers.get("Cookie", ""))
                oauth.finish(state, jar["jira_session"].value, code)
                self.server.finished = True
            except (ValueError, KeyError, TypeError, oauth.AuthProblem, OSError, httpx.HTTPError):
                return self.reply(400, "Jira 授權未完成。請核對設定並重新執行授權程式。", cookie="")
            return self.reply(303, location="/connected", cookie="")
        if self.server.finished and url.path == "/connected":
            self.server.done = True
            return self.reply(200, "Jira 已授權並驗證自動換發。可關閉此視窗。")
        self.reply(404)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--configure", action="store_true", help="首次設定專用 OAuth App")
    args = parser.parse_args()
    if DEMO or env("JIRA_MODE") != "live" or env("JIRA_AUTH_MODE") != "oauth":
        raise SystemExit("請先關閉內建帳號登入（DEMO_LOGIN=false）再啟用 Jira OAuth。")
    who = oauth.binding()
    if args.configure:
        client_id = input("Client ID > ").strip()
        secret = getpass.getpass("Client secret > ").strip()
        if not client_id or not secret:
            raise SystemExit("App 設定不完整。")
        with oauth.exclusive():
            current = oauth.get("oauthapp")
            if current and (current["who"] != who or current["client_id"] != client_id):
                raise SystemExit("此 Windows 帳號已綁定其他 App 或工作區。")
            oauth.put("oauthapp", {"client_id": client_id, "client_secret": secret, "who": who})
    oauth.credentials()
    with HTTPServer(BIND, Handler) as server:
        server.timeout = 1
        server.begin = "/start/" + secrets.token_urlsafe(32)
        server.finished = server.done = False
        deadline = time.monotonic() + 900
        if not webbrowser.open(oauth.LOCAL + server.begin):
            raise SystemExit("無法開啟本機瀏覽器。")
        while not server.done and time.monotonic() < deadline:
            server.handle_request()
        if not server.finished:
            raise SystemExit("Jira 授權已逾時。")
    print("已核對 Jira 帳號、專案、工單和換發結果。")


if __name__ == "__main__":
    try:
        main()
    except (oauth.AuthProblem, OSError, KeyError, ValueError):
        raise SystemExit("無法完成設定。請檢查 Windows 使用者、設定與本機連接埠。") from None
