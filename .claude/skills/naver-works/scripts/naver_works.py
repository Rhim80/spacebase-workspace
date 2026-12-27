import argparse
import datetime
import http.server
import json
import os
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except Exception:
        pass

SCRIPT_DIR = Path(__file__).resolve().parent
TOKEN_PATH = Path.home() / ".config" / "naver-works" / "tokens.json"


def load_env():
    env = {}
    candidates = [SCRIPT_DIR / ".env", Path.cwd() / ".env"]
    for p in candidates:
        if not p.is_file():
            continue
        for raw in p.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k and k not in env:
                env[k] = v
    for k, v in os.environ.items():
        if k.startswith("NAVER_WORKS_"):
            env[k] = v
    return env


def cfg(env, key, default=""):
    return env.get(key, default).strip()


def auth_base(env):
    return cfg(env, "NAVER_WORKS_AUTH_BASE", "https://auth.worksmobile.com").rstrip("/")


def api_base(env):
    return cfg(env, "NAVER_WORKS_API_BASE", "https://www.worksapis.com").rstrip("/")


def token_file(env):
    custom = cfg(env, "NAVER_WORKS_TOKEN_PATH")
    return Path(custom).expanduser() if custom else TOKEN_PATH


def save_tokens(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    if os.name != "nt":
        os.chmod(path, 0o600)


def read_tokens(path):
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def require_client(env):
    cid = cfg(env, "NAVER_WORKS_CLIENT_ID")
    csec = cfg(env, "NAVER_WORKS_CLIENT_SECRET")
    if not cid or cid == "your_client_id_here" or not csec or csec == "your_client_secret_here":
        raise SystemExit(
            f"ERROR: {SCRIPT_DIR / '.env'} 에 NAVER_WORKS_CLIENT_ID 와 NAVER_WORKS_CLIENT_SECRET 을 먼저 채워 주세요."
        )
    return cid, csec


def http_request(method, url, headers=None, params=None, data_bytes=None, timeout=30):
    full_url = url
    if params:
        sep = "&" if "?" in full_url else "?"
        full_url = f"{full_url}{sep}{urllib.parse.urlencode(params, doseq=True)}"
    req = urllib.request.Request(full_url, data=data_bytes, headers=headers or {}, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = resp.status
            text = resp.read().decode("utf-8", errors="replace")
            return status, text
    except urllib.error.HTTPError as exc:
        err_text = exc.read().decode("utf-8", errors="replace") if exc.fp else str(exc)
        return exc.code, err_text
    except urllib.error.URLError as exc:
        raise SystemExit(f"ERROR: 네트워크 연결 실패 ({url}): {exc.reason}") from exc


def extract_code_value(raw_value):
    val = raw_value.strip()
    if "://" in val or "code=" in val:
        parsed = urllib.parse.urlparse(val)
        qs = urllib.parse.parse_qs(parsed.query if parsed.query else val)
        if qs.get("code"):
            return qs["code"][0].strip()
    return val


def exchange_token(env, form_data):
    url = f"{auth_base(env)}/oauth2/v2.0/token"
    encoded = urllib.parse.urlencode(form_data).encode("utf-8")
    status, text = http_request(
        "POST",
        url,
        headers={"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"},
        data_bytes=encoded,
        timeout=20,
    )
    if not (200 <= status < 300):
        raise SystemExit(f"ERROR: 토큰 요청 실패 ({status}): {text}")
    payload = json.loads(text)
    expires_in = int(payload.get("expires_in", 86400))
    now = int(time.time())
    return {
        "access_token": payload["access_token"],
        "refresh_token": payload.get("refresh_token", ""),
        "scope": payload.get("scope", ""),
        "token_type": payload.get("token_type", "Bearer"),
        "obtained_at": now,
        "expires_at": now + expires_in - 120,
    }


def issue_jwt_token(env):
    try:
        import jwt
    except ImportError as exc:
        raise SystemExit(
            "ERROR: JWT 모드는 PyJWT 와 cryptography 가 필요합니다. "
            "python -m pip install -r .claude/skills/naver-works/scripts/requirements-jwt.txt"
        ) from exc
    cid, csec = require_client(env)
    sa = cfg(env, "NAVER_WORKS_SERVICE_ACCOUNT")
    key_path = cfg(env, "NAVER_WORKS_PRIVATE_KEY_PATH")
    scopes = cfg(env, "NAVER_WORKS_SCOPES")
    if not sa or not key_path:
        raise SystemExit("ERROR: JWT 모드는 NAVER_WORKS_SERVICE_ACCOUNT 와 NAVER_WORKS_PRIVATE_KEY_PATH 가 필요합니다.")
    private_key = Path(key_path).expanduser().read_text(encoding="utf-8")
    now = int(time.time())
    assertion = jwt.encode(
        {"iss": cid, "sub": sa, "iat": now, "exp": now + 3000},
        private_key,
        algorithm="RS256",
        headers={"typ": "JWT", "alg": "RS256"},
    )
    tokens = exchange_token(
        env,
        {
            "assertion": assertion,
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "client_id": cid,
            "client_secret": csec,
            "scope": scopes,
        },
    )
    tokens["auth_mode"] = "jwt"
    save_tokens(token_file(env), tokens)
    return tokens["access_token"]


def get_access_token(env):
    mode = cfg(env, "NAVER_WORKS_AUTH_MODE", "oauth").lower()
    tpath = token_file(env)
    tokens = read_tokens(tpath)
    now = int(time.time())
    if tokens.get("access_token") and tokens.get("expires_at", 0) > now and tokens.get("auth_mode", "oauth") == mode:
        return tokens["access_token"]
    if mode == "jwt":
        return issue_jwt_token(env)
    cid, csec = require_client(env)
    refresh = tokens.get("refresh_token", "")
    if not refresh:
        raise SystemExit("ERROR: 저장된 로그인 토큰이 없습니다. 먼저 `login` 명령으로 네이버웍스 OAuth 로그인을 해 주세요.")
    refreshed = exchange_token(
        env,
        {
            "grant_type": "refresh_token",
            "client_id": cid,
            "client_secret": csec,
            "refresh_token": refresh,
        },
    )
    if not refreshed.get("refresh_token"):
        refreshed["refresh_token"] = refresh
    refreshed["auth_mode"] = "oauth"
    save_tokens(tpath, refreshed)
    return refreshed["access_token"]


def build_authorize_url(env, state):
    cid, _ = require_client(env)
    redirect_uri = cfg(env, "NAVER_WORKS_REDIRECT_URI", "http://127.0.0.1:8789/callback")
    scopes = cfg(
        env,
        "NAVER_WORKS_SCOPES",
        "user.read mail.read calendar.read businessSupport.attendance.read businessSupport.approval.read",
    )
    params = urllib.parse.urlencode(
        {
            "client_id": cid,
            "redirect_uri": redirect_uri,
            "scope": scopes,
            "response_type": "code",
            "state": state,
        }
    )
    return f"{auth_base(env)}/oauth2/v2.0/authorize?{params}", redirect_uri


def capture_oauth_code(redirect_uri, expected_state, timeout_sec=90):
    parsed = urllib.parse.urlparse(redirect_uri)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or 8789
    target_path = parsed.path or "/callback"
    captured = {"code": None, "error": None}

    class CallbackHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            req = urllib.parse.urlparse(self.path)
            if req.path != target_path:
                self.send_response(404)
                self.end_headers()
                return
            qs = urllib.parse.parse_qs(req.query)
            state = (qs.get("state") or [""])[0]
            if state != expected_state:
                captured["error"] = "state 불일치"
                body = "인증 state 값이 일치하지 않습니다. 창을 닫고 다시 시도해 주세요."
            elif "error" in qs:
                captured["error"] = (qs.get("error_description") or qs.get("error") or ["OAuth 오류"])[0]
                body = f"인증 실패: {captured['error']}"
            else:
                captured["code"] = (qs.get("code") or [""])[0]
                body = "네이버웍스 인증이 완료되었습니다. 이 창을 닫고 Claude Code로 돌아가세요."
            encoded = f"<html><meta charset='utf-8'><body><p>{body}</p></body></html>".encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def log_message(self, fmt, *args):
            return

    try:
        server = http.server.HTTPServer((host, port), CallbackHandler)
    except OSError as exc:
        raise SystemExit(
            f"ERROR: 로컬 콜백 포트({host}:{port})를 열지 못했습니다 ({exc}). "
            "`login --url-only` 로 주소를 연 뒤 리다이렉트 주소 전체를 `login --code <주소>` 로 넘겨 주세요."
        ) from exc
    server.timeout = 1.0
    deadline = time.time() + timeout_sec
    try:
        while time.time() < deadline and not captured["code"] and not captured["error"]:
            server.handle_request()
    finally:
        server.server_close()
    if captured["error"]:
        raise SystemExit(f"ERROR: OAuth 인증 실패 — {captured['error']}")
    if not captured["code"]:
        raise SystemExit(
            f"ERROR: 인증 대기 시간({timeout_sec}초)이 지났습니다. "
            "`login --url-only` 로 주소를 열고 로그인한 뒤, 리다이렉트된 주소 전체를 `login --code <주소>` 로 넘겨 주세요."
        )
    return captured["code"]


def cmd_status(env, _args):
    env_file = SCRIPT_DIR / ".env"
    tpath = token_file(env)
    tokens = read_tokens(tpath)
    now = int(time.time())
    expires_at = tokens.get("expires_at", 0)
    cid = cfg(env, "NAVER_WORKS_CLIENT_ID")
    csec = cfg(env, "NAVER_WORKS_CLIENT_SECRET")
    out = {
        "env_file_exists": env_file.is_file(),
        "client_configured": bool(cid and cid != "your_client_id_here" and csec and csec != "your_client_secret_here"),
        "auth_mode": cfg(env, "NAVER_WORKS_AUTH_MODE", "oauth"),
        "redirect_uri": cfg(env, "NAVER_WORKS_REDIRECT_URI", "http://127.0.0.1:8789/callback"),
        "scopes": cfg(env, "NAVER_WORKS_SCOPES"),
        "token_file": str(tpath),
        "token_present": bool(tokens.get("access_token")),
        "refresh_token_present": bool(tokens.get("refresh_token")),
        "token_valid": bool(tokens.get("access_token") and expires_at > now),
        "expires_at": datetime.datetime.fromtimestamp(expires_at).isoformat() if expires_at else None,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_login(env, args):
    mode = cfg(env, "NAVER_WORKS_AUTH_MODE", "oauth").lower()
    if mode == "jwt":
        issue_jwt_token(env)
        print(json.dumps({"status": "OK", "auth_mode": "jwt", "token_file": str(token_file(env))}, ensure_ascii=False))
        return
    cid, csec = require_client(env)
    state = secrets.token_urlsafe(16)
    url, redirect_uri = build_authorize_url(env, state)
    if args.url_only:
        print(url)
        return
    if args.code:
        code = extract_code_value(args.code)
    else:
        print(
            f"브라우저에서 네이버웍스 로그인을 {args.timeout}초 안에 진행해 주세요:\n{url}\n"
            "(시간이 지나면 `login --url-only` 로 열어 리다이렉트 주소를 `login --code <주소>` 로 넘길 수 있습니다.)",
            file=sys.stderr,
        )
        if not args.no_browser:
            webbrowser.open(url)
        code = capture_oauth_code(redirect_uri, state, timeout_sec=args.timeout)
    tokens = exchange_token(
        env,
        {
            "code": code,
            "grant_type": "authorization_code",
            "client_id": cid,
            "client_secret": csec,
            "redirect_uri": redirect_uri,
        },
    )
    tokens["auth_mode"] = "oauth"
    save_tokens(token_file(env), tokens)
    print(
        json.dumps(
            {
                "status": "OK",
                "auth_mode": "oauth",
                "scope": tokens.get("scope", ""),
                "token_file": str(token_file(env)),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def call_api(env, method, path, params=None, body=None):
    token = get_access_token(env)
    clean_path = path if path.startswith("/") else f"/{path}"
    url = f"{api_base(env)}{clean_path}"
    headers = {"Authorization": f"Bearer {token}"}
    data_bytes = None
    if body is not None:
        headers["Content-Type"] = "application/json; charset=utf-8"
        data_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")
    status, text = http_request(method.upper(), url, headers=headers, params=params, data_bytes=data_bytes, timeout=30)
    if not (200 <= status < 300):
        raise SystemExit(f"ERROR: API 호출 실패 ({status} {method.upper()} {clean_path}): {text}")
    if not text.strip():
        return {"status": status}
    try:
        return json.loads(text)
    except ValueError:
        return {"status": status, "raw": text}


def emit(data):
    print(json.dumps(data, ensure_ascii=False, indent=2))


def to_kst_iso(val, end_of_day=False):
    if "T" in val:
        return val
    return f"{val}T23:59:59+09:00" if end_of_day else f"{val}T00:00:00+09:00"


def cmd_me(env, _args):
    emit(call_api(env, "GET", "/v1.0/users/me"))


def cmd_users(env, args):
    params = {"count": args.count}
    if args.cursor:
        params["cursor"] = args.cursor
    emit(call_api(env, "GET", "/v1.0/users", params=params))


def cmd_mail_folders(env, args):
    emit(call_api(env, "GET", f"/v1.0/users/{args.user_id}/mail/mailfolders"))


def cmd_mails(env, args):
    params = {"count": args.count, "searchFilterType": args.filter_type}
    if args.unread:
        params["isUnread"] = "true"
    if args.cursor:
        params["cursor"] = args.cursor
    emit(call_api(env, "GET", f"/v1.0/users/{args.user_id}/mail/mailfolders/{args.folder_id}/children", params=params))


def cmd_mail(env, args):
    emit(call_api(env, "GET", f"/v1.0/users/{args.user_id}/mail/{args.mail_id}"))


def cmd_events(env, args):
    today = datetime.date.today()
    from_dt = to_kst_iso(args.date_from or today.isoformat(), end_of_day=False)
    until_dt = to_kst_iso(args.date_until or (today + datetime.timedelta(days=7)).isoformat(), end_of_day=True)
    params = {"fromDateTime": from_dt, "untilDateTime": until_dt}
    path = (
        f"/v1.0/users/{args.user_id}/calendars/{args.calendar_id}/events"
        if args.calendar_id
        else f"/v1.0/users/{args.user_id}/calendar/events"
    )
    emit(call_api(env, "GET", path, params=params))


def cmd_annual_leaves(env, args):
    base_date = args.base_date or datetime.date.today().isoformat()
    params = {"userId": args.user_id, "baseDate": base_date}
    emit(call_api(env, "GET", "/v1.0/business-support/attendance/annual-leaves", params=params))


def cmd_absences(env, args):
    today = datetime.date.today()
    first_day = today.replace(day=1).isoformat()
    last_day = (today + datetime.timedelta(days=31)).isoformat()
    params = {
        "fromDate": args.date_from or first_day,
        "toDate": args.date_to or last_day,
        "count": args.count,
    }
    if args.cursor:
        params["cursor"] = args.cursor
    emit(call_api(env, "GET", "/v1.0/business-support/attendance/absence-schedule", params=params))


def cmd_approvals(env, args):
    today = datetime.date.today()
    params = {
        "fromDateTime": args.date_from or today.replace(day=1).isoformat(),
        "untilDateTime": args.date_until or today.isoformat(),
        "count": args.count,
    }
    if args.doc_type:
        params["type"] = args.doc_type
    if args.form_id:
        params["documentFormId"] = args.form_id
    if args.cursor:
        params["cursor"] = args.cursor
    domain_id = args.domain_id or cfg(env, "NAVER_WORKS_DOMAIN_ID")
    if domain_id:
        params["domainId"] = domain_id
    path = (
        "/v1.0/business-support/approval/documents"
        if args.admin
        else f"/v1.0/business-support/approval/users/{args.user_id}/documents"
    )
    emit(call_api(env, "GET", path, params=params))


def cmd_approval(env, args):
    params = {}
    domain_id = args.domain_id or cfg(env, "NAVER_WORKS_DOMAIN_ID")
    if domain_id:
        params["domainId"] = domain_id
    emit(call_api(env, "GET", f"/v1.0/business-support/approval/documents/{args.doc_id}", params=params or None))


def cmd_approval_create(env, args):
    body = json.loads(Path(args.body_file).read_text(encoding="utf-8"))
    path = f"/v1.0/business-support/approval/users/{args.user_id}/documents"
    if not args.apply:
        emit(
            {
                "dry_run": True,
                "message": "미리보기 모드입니다. 실제 결재 기안을 올리려면 사용자 확인 뒤 --apply 를 붙여 실행하세요.",
                "method": "POST",
                "url": f"{api_base(env)}{path}",
                "body": body,
            }
        )
        return
    emit(call_api(env, "POST", path, body=body))


def cmd_api(env, args):
    method = args.method.upper()
    params = {}
    for item in args.query or []:
        if "=" not in item:
            raise SystemExit(f"ERROR: --query 는 key=value 형식이어야 합니다: {item}")
        k, v = item.split("=", 1)
        params[k] = v
    body = json.loads(Path(args.body_file).read_text(encoding="utf-8")) if args.body_file else None
    clean_path = args.path if args.path.startswith("/") else f"/{args.path}"
    if method != "GET" and not args.apply:
        emit(
            {
                "dry_run": True,
                "message": f"{method} 요청 미리보기입니다. 실제 반영하려면 사용자 확인 뒤 --apply 를 붙여 실행하세요.",
                "method": method,
                "url": f"{api_base(env)}{clean_path}",
                "params": params or None,
                "body": body,
            }
        )
        return
    emit(call_api(env, method, clean_path, params=params or None, body=body))


def build_parser():
    p = argparse.ArgumentParser(description="NAVER WORKS API 2.0 CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status").set_defaults(fn=cmd_status)

    pl = sub.add_parser("login")
    pl.add_argument("--url-only", action="store_true")
    pl.add_argument("--no-browser", action="store_true")
    pl.add_argument("--code", default="")
    pl.add_argument("--timeout", type=int, default=90)
    pl.set_defaults(fn=cmd_login)

    sub.add_parser("me").set_defaults(fn=cmd_me)

    pu = sub.add_parser("users")
    pu.add_argument("--count", type=int, default=50)
    pu.add_argument("--cursor", default="")
    pu.set_defaults(fn=cmd_users)

    pmf = sub.add_parser("mail-folders")
    pmf.add_argument("--user-id", default="me")
    pmf.set_defaults(fn=cmd_mail_folders)

    pms = sub.add_parser("mails")
    pms.add_argument("--user-id", default="me")
    pms.add_argument("--folder-id", required=True)
    pms.add_argument("--count", type=int, default=20)
    pms.add_argument("--unread", action="store_true")
    pms.add_argument("--filter-type", default="all", choices=["all", "mark", "attach", "tome"])
    pms.add_argument("--cursor", default="")
    pms.set_defaults(fn=cmd_mails)

    pm = sub.add_parser("mail")
    pm.add_argument("--user-id", default="me")
    pm.add_argument("--mail-id", required=True)
    pm.set_defaults(fn=cmd_mail)

    pe = sub.add_parser("events")
    pe.add_argument("--user-id", default="me")
    pe.add_argument("--calendar-id", default="")
    pe.add_argument("--from", dest="date_from", default="")
    pe.add_argument("--until", dest="date_until", default="")
    pe.set_defaults(fn=cmd_events)

    pal = sub.add_parser("annual-leaves")
    pal.add_argument("--user-id", required=True)
    pal.add_argument("--base-date", default="")
    pal.set_defaults(fn=cmd_annual_leaves)

    pab = sub.add_parser("absences")
    pab.add_argument("--from", dest="date_from", default="")
    pab.add_argument("--to", dest="date_to", default="")
    pab.add_argument("--count", type=int, default=100)
    pab.add_argument("--cursor", default="")
    pab.set_defaults(fn=cmd_absences)

    pap = sub.add_parser("approvals")
    pap.add_argument("--user-id", default="me")
    pap.add_argument("--admin", action="store_true")
    pap.add_argument("--from", dest="date_from", default="")
    pap.add_argument("--until", dest="date_until", default="")
    pap.add_argument("--type", dest="doc_type", default="")
    pap.add_argument("--form-id", default="")
    pap.add_argument("--domain-id", default="")
    pap.add_argument("--count", type=int, default=20)
    pap.add_argument("--cursor", default="")
    pap.set_defaults(fn=cmd_approvals)

    pa1 = sub.add_parser("approval")
    pa1.add_argument("--doc-id", required=True)
    pa1.add_argument("--domain-id", default="")
    pa1.set_defaults(fn=cmd_approval)

    pac = sub.add_parser("approval-create")
    pac.add_argument("--user-id", default="me")
    pac.add_argument("--body-file", required=True)
    pac.add_argument("--apply", action="store_true")
    pac.set_defaults(fn=cmd_approval_create)

    pg = sub.add_parser("api")
    pg.add_argument("method")
    pg.add_argument("path")
    pg.add_argument("--query", action="append")
    pg.add_argument("--body-file", default="")
    pg.add_argument("--apply", action="store_true")
    pg.set_defaults(fn=cmd_api)

    return p


def main():
    env = load_env()
    args = build_parser().parse_args()
    args.fn(env, args)


if __name__ == "__main__":
    main()
