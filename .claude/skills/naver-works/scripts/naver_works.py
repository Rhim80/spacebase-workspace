import argparse
import calendar
import datetime
import getpass
import hashlib
import http.server
import json
import os
import secrets
import ssl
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
CONFIG_DIR = Path.home() / ".config" / "naver-works"


def load_env():
    env = {}
    candidates = [SCRIPT_DIR / ".env", Path.cwd() / ".env"]
    for p in candidates:
        if not p.is_file():
            continue
        try:
            text = p.read_text(encoding="utf-8-sig")
        except OSError as exc:
            raise SystemExit(f"ERROR: .env 파일을 읽지 못했습니다 ({p}): {exc}") from exc
        for raw in text.splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip().lstrip("\ufeff")
            v = v.strip().strip('"').strip("'")
            if k and k not in env:
                env[k] = v
    for k, v in os.environ.items():
        if k.startswith("NAVER_WORKS_"):
            env[k] = v
    return env


def cfg(env, key, default=""):
    return env.get(key, default).strip()


def auth_mode(env):
    mode = cfg(env, "NAVER_WORKS_AUTH_MODE", "oauth").lower()
    if mode not in ("oauth", "jwt"):
        raise SystemExit(f"ERROR: NAVER_WORKS_AUTH_MODE 는 oauth 또는 jwt 여야 합니다 (현재: {mode}).")
    return mode


def auth_base(env):
    return cfg(env, "NAVER_WORKS_AUTH_BASE", "https://auth.worksmobile.com").rstrip("/")


def api_base(env):
    return cfg(env, "NAVER_WORKS_API_BASE", "https://www.worksapis.com").rstrip("/")


def app_key(env):
    cid = cfg(env, "NAVER_WORKS_CLIENT_ID") or "unconfigured"
    mode = auth_mode(env)
    return hashlib.sha256(f"{cid}:{mode}".encode("utf-8")).hexdigest()[:12]


def token_file(env):
    custom = cfg(env, "NAVER_WORKS_TOKEN_PATH")
    if custom:
        return Path(custom).expanduser()
    return CONFIG_DIR / f"tokens_{app_key(env)}.json"


def pending_file(env):
    return token_file(env).parent / f"pending_oauth_{app_key(env)}.json"


def default_callback_file(env):
    return token_file(env).parent / "callback.txt"


def write_secret_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    if os.name != "nt":
        os.chmod(path, 0o600)


def read_json_file(path, label, allow_missing=False):
    if not path.is_file():
        if allow_missing:
            return {}
        raise SystemExit(f"ERROR: {label} 파일이 없습니다: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"ERROR: {label} 파일 형식이 손상되었습니다 ({path}): {exc}") from exc
    if not isinstance(data, dict):
        raise SystemExit(f"ERROR: {label} 파일은 JSON 객체({{...}})여야 합니다 ({path}).")
    return data


def read_tokens(path):
    return read_json_file(path, "토큰 저장", allow_missing=True)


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


def parse_callback_input(raw_value):
    val = raw_value.strip()
    if not val:
        raise SystemExit("ERROR: 리다이렉트 주소가 비어 있습니다.")
    parsed = urllib.parse.urlparse(val)
    qs = urllib.parse.parse_qs(parsed.query if parsed.query else val)
    error = (qs.get("error_description") or qs.get("error") or [""])[0].strip()
    code = (qs.get("code") or [""])[0].strip()
    state = (qs.get("state") or [""])[0].strip()
    return code, state, error


def exchange_token(env, form_data, client_id, mode):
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
    try:
        payload = json.loads(text)
    except ValueError as exc:
        raise SystemExit(f"ERROR: 토큰 서버가 올바른 JSON을 돌려주지 않았습니다: {exc}") from exc
    if not isinstance(payload, dict) or not payload.get("access_token"):
        raise SystemExit("ERROR: 토큰 응답에 access_token 이 없습니다. 앱 설정과 Scope 를 확인하세요.")
    raw_exp = payload.get("expires_in", 86400)
    try:
        expires_in = int(raw_exp)
    except (TypeError, ValueError) as exc:
        raise SystemExit(f"ERROR: 토큰 응답의 expires_in 값이 숫자가 아닙니다: {raw_exp!r}") from exc
    now = int(time.time())
    return {
        "client_id": client_id,
        "auth_mode": mode,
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
            "source .claude/venv.sh && python -m pip install -r .claude/skills/naver-works/scripts/requirements-jwt.txt"
        ) from exc
    cid, csec = require_client(env)
    sa = cfg(env, "NAVER_WORKS_SERVICE_ACCOUNT")
    key_path = cfg(env, "NAVER_WORKS_PRIVATE_KEY_PATH")
    scopes = cfg(env, "NAVER_WORKS_SCOPES", default_scopes("jwt"))
    if not sa or not key_path:
        raise SystemExit("ERROR: JWT 모드는 NAVER_WORKS_SERVICE_ACCOUNT 와 NAVER_WORKS_PRIVATE_KEY_PATH 가 필요합니다.")
    if "mail" in scopes.split() or "mail.read" in scopes.split():
        raise SystemExit("ERROR: 네이버웍스 메일 권한(mail/mail.read)은 서비스 계정(JWT)에서 사용할 수 없습니다. NAVER_WORKS_SCOPES 에서 제외하세요.")
    try:
        private_key = Path(key_path).expanduser().read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise SystemExit(f"ERROR: JWT 개인키 파일을 읽지 못했습니다 ({key_path}): {exc}") from exc
    now = int(time.time())
    assertion = jwt.encode(
        {"iss": cid, "sub": sa, "iat": now, "exp": now + 3000},
        private_key,
        algorithm="RS256",
        headers={"typ": "JWT", "alg": "RS256"},
    )
    if isinstance(assertion, bytes):
        assertion = assertion.decode("utf-8")
    tokens = exchange_token(
        env,
        {
            "assertion": assertion,
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "client_id": cid,
            "client_secret": csec,
            "scope": scopes,
        },
        client_id=cid,
        mode="jwt",
    )
    write_secret_json(token_file(env), tokens)
    return tokens["access_token"]


def token_matches(tokens, cid, mode):
    return bool(tokens.get("client_id") == cid and tokens.get("auth_mode") == mode)


def safe_int(val, label):
    if val in (None, ""):
        return 0
    try:
        return int(val)
    except (TypeError, ValueError) as exc:
        raise SystemExit(f"ERROR: {label} 값이 올바른 정수가 아닙니다: {val!r}") from exc


def get_access_token(env):
    mode = auth_mode(env)
    cid, csec = require_client(env)
    tpath = token_file(env)
    tokens = read_tokens(tpath)
    now = int(time.time())
    expires_at = safe_int(tokens.get("expires_at", 0), "토큰 expires_at")
    if tokens.get("access_token") and token_matches(tokens, cid, mode) and expires_at > now:
        return tokens["access_token"]
    if mode == "jwt":
        return issue_jwt_token(env)
    refresh = tokens.get("refresh_token", "") if token_matches(tokens, cid, mode) else ""
    if not refresh:
        raise SystemExit("ERROR: 현재 앱 설정에 맞는 로그인 토큰이 없습니다. 먼저 `login` 명령으로 네이버웍스 OAuth 로그인을 해 주세요.")
    refreshed = exchange_token(
        env,
        {
            "grant_type": "refresh_token",
            "client_id": cid,
            "client_secret": csec,
            "refresh_token": refresh,
        },
        client_id=cid,
        mode="oauth",
    )
    if not refreshed.get("refresh_token"):
        refreshed["refresh_token"] = refresh
    write_secret_json(tpath, refreshed)
    return refreshed["access_token"]


def default_scopes(mode):
    if mode == "jwt":
        return "user.read calendar.read businessSupport.attendance.read businessSupport.approval.read"
    return "user.read mail.read calendar.read businessSupport.attendance.read businessSupport.approval.read"


def build_authorize_url(env, state):
    cid, _ = require_client(env)
    redirect_uri = cfg(env, "NAVER_WORKS_REDIRECT_URI", "https://127.0.0.1:8789/callback")
    scopes = cfg(env, "NAVER_WORKS_SCOPES", default_scopes("oauth"))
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


def create_callback_server(env, redirect_uri, expected_state, cid, csec):
    parsed = urllib.parse.urlparse(redirect_uri)
    scheme = parsed.scheme.lower()
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or (443 if scheme == "https" else 8789)
    target_path = parsed.path or "/callback"
    result = {"tokens": None, "error": None}

    class CallbackHandler(http.server.BaseHTTPRequestHandler):
        def _send_html(self, status_code, body_text):
            encoded = f"<html><meta charset='utf-8'><body><p>{body_text}</p></body></html>".encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def do_GET(self):
            req = urllib.parse.urlparse(self.path)
            if req.path != target_path:
                self.send_response(404)
                self.end_headers()
                return
            qs = urllib.parse.parse_qs(req.query)
            state = (qs.get("state") or [""])[0]
            if state != expected_state:
                result["error"] = "state 불일치"
                self._send_html(400, "인증 state 값이 일치하지 않습니다. 창을 닫고 다시 시도해 주세요.")
                return
            if "error" in qs:
                result["error"] = (qs.get("error_description") or qs.get("error") or ["OAuth 오류"])[0]
                self._send_html(400, f"인증 실패: {result['error']}")
                return
            code = (qs.get("code") or [""])[0].strip()
            if not code:
                result["error"] = "응답에 인증 코드(code)가 비어 있습니다"
                self._send_html(400, "인증 코드가 비어 있어 로그인에 실패했습니다. 다시 시도해 주세요.")
                return
            try:
                tokens = exchange_token(
                    env,
                    {
                        "code": code,
                        "grant_type": "authorization_code",
                        "client_id": cid,
                        "client_secret": csec,
                        "redirect_uri": redirect_uri,
                    },
                    client_id=cid,
                    mode="oauth",
                )
                write_secret_json(token_file(env), tokens)
                result["tokens"] = tokens
                self._send_html(200, "네이버웍스 인증과 토큰 저장이 완료되었습니다. 이 창을 닫고 Claude Code로 돌아가세요.")
            except SystemExit as exc:
                result["error"] = str(exc)
                self._send_html(500, "인증 응답은 받았으나 토큰 발급에 실패했습니다. Claude Code 화면의 오류를 확인해 주세요.")

        def log_message(self, fmt, *args):
            return

    try:
        server = http.server.HTTPServer((host, port), CallbackHandler)
    except OSError as exc:
        raise SystemExit(
            f"ERROR: 로컬 콜백 포트({host}:{port})를 열지 못했습니다 ({exc}). "
            "`login --prepare` 후 `login --complete` 수동 절차를 사용하세요."
        ) from exc

    if scheme == "https":
        cert_path = cfg(env, "NAVER_WORKS_TLS_CERT")
        key_path = cfg(env, "NAVER_WORKS_TLS_KEY")
        if not cert_path or not key_path:
            server.server_close()
            raise SystemExit("ERROR: HTTPS 로컬 콜백 서버는 NAVER_WORKS_TLS_CERT 와 NAVER_WORKS_TLS_KEY 가 필요합니다.")
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(certfile=str(Path(cert_path).expanduser()), keyfile=str(Path(key_path).expanduser()))
        server.socket = ctx.wrap_socket(server.socket, server_side=True)

    return server, result


def cmd_status(env, _args):
    env_file = SCRIPT_DIR / ".env"
    mode = auth_mode(env)
    cid = cfg(env, "NAVER_WORKS_CLIENT_ID")
    csec = cfg(env, "NAVER_WORKS_CLIENT_SECRET")
    configured = bool(cid and cid != "your_client_id_here" and csec and csec != "your_client_secret_here")
    tpath = token_file(env)
    tokens = read_tokens(tpath)
    now = int(time.time())
    expires_at = safe_int(tokens.get("expires_at", 0), "토큰 expires_at")
    matched = configured and token_matches(tokens, cid, mode)
    redirect_uri = cfg(env, "NAVER_WORKS_REDIRECT_URI", "https://127.0.0.1:8789/callback")
    requested_scopes = cfg(env, "NAVER_WORKS_SCOPES", default_scopes(mode))
    granted_scopes = tokens.get("scope", "") if matched else ""
    req_set = set(requested_scopes.split())
    grant_set = set(granted_scopes.split())
    scopes_match = bool(matched and req_set.issubset(grant_set)) if req_set else bool(matched)
    token_valid = bool(matched and tokens.get("access_token") and expires_at > now)
    out = {
        "env_file_exists": env_file.is_file(),
        "client_configured": configured,
        "auth_mode": mode,
        "redirect_uri": redirect_uri,
        "redirect_is_https": redirect_uri.lower().startswith("https://"),
        "requested_scopes": requested_scopes,
        "token_scopes": granted_scopes,
        "scopes_cover_requested": scopes_match,
        "reauth_recommended": bool(token_valid and not scopes_match),
        "token_file": str(tpath),
        "token_present": bool(tokens.get("access_token")),
        "token_matches_config": matched,
        "refresh_token_present": bool(matched and tokens.get("refresh_token")),
        "token_valid": bool(token_valid and scopes_match),
        "expires_at": datetime.datetime.fromtimestamp(expires_at).isoformat() if expires_at else None,
        "pending_oauth_exists": pending_file(env).is_file(),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))


def run_prepare_login(env, open_browser=False):
    cid, _ = require_client(env)
    state = secrets.token_urlsafe(24)
    url, redirect_uri = build_authorize_url(env, state)
    now = int(time.time())
    write_secret_json(
        pending_file(env),
        {
            "state": state,
            "redirect_uri": redirect_uri,
            "client_id": cid,
            "created_at": now,
            "expires_at": now + 600,
        },
    )
    if open_browser:
        webbrowser.open(url)
    emit(
        {
            "status": "PENDING_BROWSER_LOGIN",
            "authorize_url": url,
            "redirect_uri": redirect_uri,
            "expires_in_sec": 600,
            "callback_file_hint": str(default_callback_file(env)),
            "next_step": "브라우저에서 로그인·권한 승인 뒤 주소창의 전체 리다이렉트 주소를 복사하세요. Claude 대화창에 붙여 넣지 말고 callback_file_hint 파일에 저장하거나 터미널에서 `login --complete` 를 실행해 숨김 입력으로 넣으세요.",
        }
    )


def run_complete_login(env, callback_file_arg=""):
    default_cb = default_callback_file(env)
    cb_path = Path(callback_file_arg).expanduser() if callback_file_arg else default_cb
    used_default_cb = not callback_file_arg and default_cb.is_file()
    try:
        cid, csec = require_client(env)
        pfile = pending_file(env)
        pending = read_json_file(pfile, "대기 중 OAuth 상태")
        now = int(time.time())
        if safe_int(pending.get("expires_at", 0), "대기 OAuth expires_at") < now:
            pfile.unlink(missing_ok=True)
            raise SystemExit("ERROR: 로그인 대기 시간(10분)이 지났습니다. `login --prepare` 부터 다시 시작하세요.")
        if pending.get("client_id") != cid:
            raise SystemExit("ERROR: 대기 중 OAuth 상태의 Client ID 와 현재 .env 설정이 다릅니다. `login --prepare` 를 다시 실행하세요.")

        if callback_file_arg or used_default_cb:
            if not cb_path.is_file():
                raise SystemExit(f"ERROR: 리다이렉트 주소 파일이 없습니다: {cb_path}")
            raw_input_val = cb_path.read_text(encoding="utf-8-sig").strip()
        elif not sys.stdin.isatty():
            raw_input_val = sys.stdin.read().strip()
        else:
            raw_input_val = getpass.getpass("리다이렉트된 주소 전체를 붙여 넣고 Enter (화면에 표시되지 않음): ").strip()

        code, state, err = parse_callback_input(raw_input_val)
        if err:
            raise SystemExit(f"ERROR: OAuth 인증 실패 — {err}")
        if not state or state != pending.get("state"):
            raise SystemExit("ERROR: OAuth state 값이 일치하지 않습니다. 주소 전체를 복사했는지 확인하고 `login --prepare` 부터 다시 진행하세요.")
        if not code:
            raise SystemExit("ERROR: 리다이렉트 주소에 code 값이 없습니다.")
        tokens = exchange_token(
            env,
            {
                "code": code,
                "grant_type": "authorization_code",
                "client_id": cid,
                "client_secret": csec,
                "redirect_uri": pending["redirect_uri"],
            },
            client_id=cid,
            mode="oauth",
        )
        write_secret_json(token_file(env), tokens)
        pfile.unlink(missing_ok=True)
    finally:
        if used_default_cb and default_cb.is_file():
            default_cb.unlink(missing_ok=True)

    emit(
        {
            "status": "OK",
            "auth_mode": "oauth",
            "scope": tokens.get("scope", ""),
            "token_file": str(token_file(env)),
        }
    )


def cmd_login(env, args):
    mode = auth_mode(env)
    if mode == "jwt":
        issue_jwt_token(env)
        emit({"status": "OK", "auth_mode": "jwt", "token_file": str(token_file(env)), "verify_hint": "users --count 1"})
        return
    if args.complete:
        run_complete_login(env, callback_file_arg=args.callback_file)
        return
    if args.prepare:
        run_prepare_login(env, open_browser=not args.no_browser)
        return

    cid, csec = require_client(env)
    redirect_uri = cfg(env, "NAVER_WORKS_REDIRECT_URI", "https://127.0.0.1:8789/callback")
    has_tls = bool(cfg(env, "NAVER_WORKS_TLS_CERT") and cfg(env, "NAVER_WORKS_TLS_KEY"))
    if redirect_uri.lower().startswith("https://") and not has_tls:
        run_prepare_login(env, open_browser=not args.no_browser)
        return

    state = secrets.token_urlsafe(24)
    url, redirect_uri = build_authorize_url(env, state)
    server, result = create_callback_server(env, redirect_uri, state, cid, csec)
    server.timeout = 1.0
    deadline = time.time() + args.timeout
    try:
        print(f"브라우저에서 네이버웍스 로그인을 {args.timeout}초 안에 진행해 주세요:\n{url}", file=sys.stderr)
        if not args.no_browser:
            webbrowser.open(url)
        while time.time() < deadline and not result["tokens"] and not result["error"]:
            server.handle_request()
    finally:
        server.server_close()

    if result["error"]:
        raise SystemExit(f"ERROR: OAuth 인증 실패 — {result['error']}")
    if not result["tokens"]:
        raise SystemExit(
            f"ERROR: 인증 대기 시간({args.timeout}초)이 지났습니다. "
            "`login --prepare` 실행 후 로그인하고 `login --complete` 로 마무리하세요."
        )
    emit(
        {
            "status": "OK",
            "auth_mode": "oauth",
            "scope": result["tokens"].get("scope", ""),
            "token_file": str(token_file(env)),
        }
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


def qseg(value):
    return urllib.parse.quote(str(value), safe="")


def parse_iso_date(val, label):
    if len(val) != 10:
        raise SystemExit(f"ERROR: {label} 날짜 형식이 올바르지 않습니다 (YYYY-MM-DD): {val}")
    try:
        return datetime.date.fromisoformat(val)
    except ValueError as exc:
        raise SystemExit(f"ERROR: {label} 날짜 형식이 올바르지 않습니다 (YYYY-MM-DD): {val}") from exc


def parse_iso_datetime(val, end_of_day, label):
    if "T" in val:
        norm = val[:-1] + "+00:00" if val.endswith("Z") else val
        try:
            dt = datetime.datetime.fromisoformat(norm)
        except ValueError as exc:
            raise SystemExit(f"ERROR: {label} 날짜시간 형식이 올바르지 않습니다 (ISO-8601): {val}") from exc
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone(datetime.timedelta(hours=9)))
        return dt, val
    d = parse_iso_date(val, label)
    tz = datetime.timezone(datetime.timedelta(hours=9))
    if end_of_day:
        return datetime.datetime(d.year, d.month, d.day, 23, 59, 59, tzinfo=tz), f"{val}T23:59:59+09:00"
    return datetime.datetime(d.year, d.month, d.day, 0, 0, 0, tzinfo=tz), f"{val}T00:00:00+09:00"


def validate_date_range(start_str, end_str, max_days=None):
    d1 = parse_iso_date(start_str, "시작일")
    d2 = parse_iso_date(end_str, "종료일")
    if d1 > d2:
        raise SystemExit(f"ERROR: 시작일({start_str})이 종료일({end_str})보다 늦습니다.")
    if max_days is not None and (d2 - d1).days > max_days:
        raise SystemExit(f"ERROR: 공식 API 규격상 조회 기간은 최대 {max_days}일입니다 ({start_str} ~ {end_str}).")


def validate_count(val, lo, hi, cmd_name):
    if not (lo <= val <= hi):
        raise SystemExit(f"ERROR: {cmd_name} 의 --count 는 {lo}~{hi} 사이여야 합니다 (현재: {val}).")


def ensure_oauth_only(env, feature):
    if auth_mode(env) == "jwt":
        raise SystemExit(f"ERROR: {feature} 은(는) 네이버웍스 공식 규격상 서비스 계정(JWT)에서 사용할 수 없습니다. OAuth 2.0 사용자 인증 모드를 사용하세요.")


def ensure_not_me_in_jwt(env, user_id):
    if auth_mode(env) == "jwt" and str(user_id).strip().lower() == "me":
        raise SystemExit("ERROR: 서비스 계정(JWT) 모드에서는 'me'를 사용할 수 없습니다. 실제 구성원 ID 또는 이메일을 --user-id 로 지정하세요.")


def to_kst_iso(val, end_of_day=False):
    if "T" in val:
        return val
    parse_iso_date(val, "일정")
    return f"{val}T23:59:59+09:00" if end_of_day else f"{val}T00:00:00+09:00"


def payload_hash(method, path, params, body):
    canonical = json.dumps(
        {"method": method.upper(), "path": path, "params": params, "body": body},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:12]


def cmd_me(env, _args):
    ensure_oauth_only(env, "me (/v1.0/users/me)")
    data = call_api(env, "GET", "/v1.0/users/me")
    if not isinstance(data, dict) or not data.get("userId"):
        raise SystemExit("ERROR: /v1.0/users/me 응답에 구성원 정보(userId)가 없습니다. 인증 상태나 API 주소를 확인하세요.")
    emit(data)


def cmd_users(env, args):
    validate_count(args.count, 1, 100, "users")
    params = {"count": args.count}
    if args.cursor:
        params["cursor"] = args.cursor
    emit(call_api(env, "GET", "/v1.0/users", params=params))


def cmd_mail_folders(env, args):
    ensure_oauth_only(env, "메일함 조회")
    emit(call_api(env, "GET", f"/v1.0/users/{qseg(args.user_id)}/mail/mailfolders"))


def cmd_mails(env, args):
    ensure_oauth_only(env, "메일 목록 조회")
    validate_count(args.count, 5, 200, "mails")
    params = {"count": args.count, "searchFilterType": args.filter_type}
    if args.unread:
        params["isUnread"] = "true"
    if args.cursor:
        params["cursor"] = args.cursor
    emit(call_api(env, "GET", f"/v1.0/users/{qseg(args.user_id)}/mail/mailfolders/{qseg(args.folder_id)}/children", params=params))


def cmd_mail(env, args):
    ensure_oauth_only(env, "메일 상세 조회")
    emit(call_api(env, "GET", f"/v1.0/users/{qseg(args.user_id)}/mail/{qseg(args.mail_id)}"))


def cmd_events(env, args):
    ensure_not_me_in_jwt(env, args.user_id)
    today = datetime.date.today()
    from_raw = args.date_from or today.isoformat()
    until_raw = args.date_until or (today + datetime.timedelta(days=7)).isoformat()
    dt1, from_iso = parse_iso_datetime(from_raw, False, "일정 시작")
    dt2, until_iso = parse_iso_datetime(until_raw, True, "일정 종료")
    if dt1 > dt2:
        raise SystemExit(f"ERROR: 시작 일시({from_iso})가 종료 일시({until_iso})보다 늦습니다.")
    if args.calendar_id and (dt2 - dt1) > datetime.timedelta(days=31):
        raise SystemExit(f"ERROR: 지정 캘린더 조회 기간은 공식 규격상 최대 31일입니다 ({from_iso} ~ {until_iso}).")
    params = {"fromDateTime": from_iso, "untilDateTime": until_iso}
    path = (
        f"/v1.0/users/{qseg(args.user_id)}/calendars/{qseg(args.calendar_id)}/events"
        if args.calendar_id
        else f"/v1.0/users/{qseg(args.user_id)}/calendar/events"
    )
    emit(call_api(env, "GET", path, params=params))


def cmd_annual_leaves(env, args):
    ensure_not_me_in_jwt(env, args.user_id)
    base_date = args.base_date or datetime.date.today().isoformat()
    parse_iso_date(base_date, "기준일")
    params = {"userId": args.user_id, "baseDate": base_date}
    emit(call_api(env, "GET", "/v1.0/business-support/attendance/annual-leaves", params=params))


def cmd_absences(env, args):
    validate_count(args.count, 1, 100, "absences")
    today = datetime.date.today()
    first_day = today.replace(day=1).isoformat()
    last_dom = calendar.monthrange(today.year, today.month)[1]
    last_day = today.replace(day=last_dom).isoformat()
    from_date = args.date_from or first_day
    to_date = args.date_to or last_day
    validate_date_range(from_date, to_date)
    params = {"fromDate": from_date, "toDate": to_date, "count": args.count}
    if args.cursor:
        params["cursor"] = args.cursor
    emit(call_api(env, "GET", "/v1.0/business-support/attendance/absence-schedule", params=params))


def cmd_approvals(env, args):
    validate_count(args.count, 10, 50, "approvals")
    today = datetime.date.today()
    from_date = args.date_from or today.replace(day=1).isoformat()
    until_date = args.date_until or today.isoformat()
    validate_date_range(from_date, until_date, max_days=31)
    params = {"fromDateTime": from_date, "untilDateTime": until_date, "count": args.count}
    if args.doc_type:
        params["type"] = args.doc_type
    if args.form_id:
        params["documentFormId"] = args.form_id
    if args.cursor:
        params["cursor"] = args.cursor
    if args.admin:
        domain_id = args.domain_id or cfg(env, "NAVER_WORKS_DOMAIN_ID")
        if domain_id:
            params["domainId"] = domain_id
        path = "/v1.0/business-support/approval/documents"
    else:
        ensure_not_me_in_jwt(env, args.user_id)
        path = f"/v1.0/business-support/approval/users/{qseg(args.user_id)}/documents"
    emit(call_api(env, "GET", path, params=params))


def cmd_approval(env, args):
    params = {}
    domain_id = args.domain_id or cfg(env, "NAVER_WORKS_DOMAIN_ID")
    if domain_id:
        params["domainId"] = domain_id
    emit(call_api(env, "GET", f"/v1.0/business-support/approval/documents/{qseg(args.doc_id)}", params=params or None))


def cmd_approval_create(env, args):
    ensure_not_me_in_jwt(env, args.user_id)
    body = read_json_file(Path(args.body_file), "결재 기안 JSON")
    missing = [k for k in ("title", "documentFormId", "documentBody") if not body.get(k)]
    if missing:
        raise SystemExit(f"ERROR: 공식 결재 기안 API 필수 항목이 비어 있습니다: {', '.join(missing)}")
    if not isinstance(body["title"], str) or not body["title"].strip():
        raise SystemExit("ERROR: title 은 비어 있지 않은 문자열이어야 합니다.")
    if not isinstance(body["documentFormId"], str) or not body["documentFormId"].strip():
        raise SystemExit("ERROR: documentFormId 는 비어 있지 않은 문자열이어야 합니다.")
    if not isinstance(body["documentBody"], list) or len(body["documentBody"]) == 0:
        raise SystemExit("ERROR: 공식 결재 기안 API 규격상 documentBody 는 비어 있지 않은 배열([...])이어야 합니다.")
    path = f"/v1.0/business-support/approval/users/{qseg(args.user_id)}/documents"
    chash = payload_hash("POST", path, None, body)
    if not args.apply:
        emit(
            {
                "dry_run": True,
                "confirm_hash": chash,
                "message": f"미리보기 모드입니다. 실제 결재 기안을 올리려면 사용자 확인 뒤 `--apply --confirm-hash {chash}` 를 붙여 실행하세요.",
                "method": "POST",
                "url": f"{api_base(env)}{path}",
                "body": body,
            }
        )
        return
    if args.confirm_hash != chash:
        raise SystemExit(
            f"ERROR: 승인 확인 해시(--confirm-hash)가 미리보기 내용과 일치하지 않습니다. "
            f"먼저 `--apply` 없이 미리보기를 다시 확인하고 `--confirm-hash {chash}` 를 함께 넘기세요."
        )
    emit(call_api(env, "POST", path, body=body))


def cmd_api(env, args):
    method = args.method.upper()
    params = []
    for item in args.query or []:
        if "=" not in item:
            raise SystemExit(f"ERROR: --query 는 key=value 형식이어야 합니다: {item}")
        k, v = item.split("=", 1)
        params.append((k, v))
    body = read_json_file(Path(args.body_file), "요청 본문 JSON") if args.body_file else None
    clean_path = args.path if args.path.startswith("/") else f"/{args.path}"
    if method != "GET":
        chash = payload_hash(method, clean_path, params, body)
        if not args.apply:
            emit(
                {
                    "dry_run": True,
                    "confirm_hash": chash,
                    "message": f"{method} 요청 미리보기입니다. 실제 반영하려면 사용자 확인 뒤 `--apply --confirm-hash {chash}` 를 붙여 실행하세요.",
                    "method": method,
                    "url": f"{api_base(env)}{clean_path}",
                    "params": params or None,
                    "body": body,
                }
            )
            return
        if args.confirm_hash != chash:
            raise SystemExit(
                f"ERROR: 승인 확인 해시(--confirm-hash)가 미리보기 내용과 일치하지 않습니다. "
                f"미리보기를 확인한 뒤 `--confirm-hash {chash}` 를 함께 넘기세요."
            )
    emit(call_api(env, method, clean_path, params=params or None, body=body))


def build_parser():
    p = argparse.ArgumentParser(description="NAVER WORKS API 2.0 CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status").set_defaults(fn=cmd_status)

    pl = sub.add_parser("login")
    pl.add_argument("--prepare", action="store_true")
    pl.add_argument("--complete", action="store_true")
    pl.add_argument("--callback-file", default="")
    pl.add_argument("--no-browser", action="store_true")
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
    pap.add_argument("--type", dest="doc_type", default="", choices=["", "pending", "upcoming", "approved", "completed"])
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
    pac.add_argument("--confirm-hash", default="")
    pac.set_defaults(fn=cmd_approval_create)

    pg = sub.add_parser("api")
    pg.add_argument("method")
    pg.add_argument("path")
    pg.add_argument("--query", action="append")
    pg.add_argument("--body-file", default="")
    pg.add_argument("--apply", action="store_true")
    pg.add_argument("--confirm-hash", default="")
    pg.set_defaults(fn=cmd_api)

    return p


def main():
    env = load_env()
    args = build_parser().parse_args()
    args.fn(env, args)


if __name__ == "__main__":
    main()
