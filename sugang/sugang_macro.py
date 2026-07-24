# -*- coding: utf-8 -*-
"""
상명대학교(smu.ac.kr) 학수번호 수강신청 매크로
========================================================
Packet.txt 에서 분석한 흐름을 재현한다.

  1. 로그인   : POST https://smsso.smu.ac.kr/Login.do  (SSO)
               -> 302 -> sso_identify.jsp 리다이렉트 체인 -> sugang.smu.ac.kr 세션 획득
  2. 조회     : POST https://sugang.smu.ac.kr/UcrTlsn/list.do  (학수번호/분반으로 강좌 조회)
  3. 신청     : POST https://sugang.smu.ac.kr/UcrTlsn/....do   (신청 버튼 요청)

동작 목표
  - 1초에 1번:  세션 초기화 조회 -> 학수번호/분반 조회 -> 신청
  - 1차 희망 강좌를 잡을 때까지 반복, 잡으면 자동으로 2차로 전환
  - 모든 진행 상황은 터미널(LOG)에 실시간 출력

주의
  - 본인 계정/본인 수강신청을 자동화하는 용도로만 사용한다.
  - 서버 부하를 고려해 요청 간격(REQUEST_INTERVAL)은 1초 이상으로 유지한다.
"""

import sys
import json
import time
import random
import getpass
import logging
import argparse
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlencode

try:
    import requests
except ImportError:
    print("[!] requests 모듈이 필요합니다.  pip install requests")
    sys.exit(1)

# 컬러 출력(colorama) — 없으면 색 없이 동작
try:
    from colorama import init as _colorama_init, Fore, Style
    _colorama_init(autoreset=True)
    _COLOR = True
except ImportError:  # pragma: no cover
    _COLOR = False

    class _Dummy:
        def __getattr__(self, _):
            return ""

    Fore = Style = _Dummy()


# ---------------------------------------------------------------------------
# 상수 / 엔드포인트  (Packet.txt 기준)
# ---------------------------------------------------------------------------
SSO_HOST = "https://smsso.smu.ac.kr"
SUGANG_HOST = "https://sugang.smu.ac.kr"

LOGIN_URL = f"{SSO_HOST}/Login.do"
# 로그인 성공 후 리다이렉트되는 SSO 식별 페이지의 RelayState
RELAY_STATE = "https://smsso.smu.ac.kr/agree/main.jsp"

# 전체 강의조회 (필요 시 사용 — 직접신청 방식에서는 미사용)
QUERY_URL = f"{SUGANG_HOST}/UcrTlsn/list.do"

# 신청 — 학수번호+분반을 넣어 바로 수강신청되는 직접신청 API (Packet.txt 확인됨)
REGISTER_URL = f"{SUGANG_HOST}/UcrTlsn/tlsnAplyDirect.do"

# 수강신청내역 조회(HTML) — 검증용. 실제 endpoint 캡처 시 교체 (미설정 시 JSON 응답으로 판정)
VERIFY_URL = f"{SUGANG_HOST}/UcrTlsn/list.do"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36"
)

# 사람처럼 보이도록 요청 간격을 랜덤화한다.
INTERVAL_MIN = 0.5       # 최소 간격(초)
INTERVAL_MAX = 2.0       # 최대 간격(초)
PAUSE_CHANCE = 0.08      # 매 시도마다 이 확률로 "잠깐 멈춤" 발생
PAUSE_MIN = 3.0          # 멈춤 최소(초)
PAUSE_MAX = 7.0          # 멈춤 최대(초)
MAX_ATTEMPTS = 0         # 0 = 무제한 반복

# 신청 결과 상태
ST_SUCCESS = "SUCCESS"     # 신청 성공
ST_DUPLICATE = "DUPLICATE" # 이미 신청됨(중복) → 확보로 간주
ST_FULL = "FULL"           # 인원 초과 → 계속 재시도
ST_FAIL = "FAIL"           # 기타 실패 → 재시도
ST_ERROR = "ERROR"         # 네트워크/파싱 오류 → 재시도


# ---------------------------------------------------------------------------
# 설정 데이터 구조
# ---------------------------------------------------------------------------
@dataclass
class Course:
    """희망 강좌 (학수번호 + 분반)"""
    sbj_no: str          # 학수번호
    dcls_no: str         # 분반

    def __post_init__(self):
        self.sbj_no = (self.sbj_no or "").strip()
        self.dcls_no = (self.dcls_no or "").strip()

    def label(self) -> str:
        return f"{self.sbj_no}-{self.dcls_no}" if self.dcls_no else self.sbj_no

    def sbj_variants(self) -> set:
        """학수번호 표기 변형 (하이픈/공백 제거, 대문자)."""
        base = self.sbj_no.upper()
        out = {base, base.replace("-", ""), base.replace(" ", "")}
        return {v for v in out if v}

    def dcls_variants(self) -> set:
        """분반 표기 변형 ('1' == '01' == '001' 등)."""
        d = self.dcls_no.strip()
        if not d:
            return set()
        out = {d, d.lstrip("0") or "0"}
        if d.isdigit():
            n = int(d)
            out |= {str(n), f"{n:02d}", f"{n:03d}"}
        return {v for v in out if v}


@dataclass
class Config:
    user_id: str = ""            # 학번
    user_password: str = ""      # 비밀번호
    courses: list = field(default_factory=list)   # [1차, 2차, ...] 우선순위 순
    # 사람처럼 보이는 랜덤 간격
    interval_min: float = INTERVAL_MIN
    interval_max: float = INTERVAL_MAX
    pause_chance: float = PAUSE_CHANCE
    pause_min: float = PAUSE_MIN
    pause_max: float = PAUSE_MAX

    @staticmethod
    def load(path: Path) -> "Config":
        data = json.loads(path.read_text(encoding="utf-8"))
        courses = [Course(c["sbj_no"], c["dcls_no"]) for c in data.get("courses", [])]
        return Config(
            user_id=str(data.get("user_id", "")),
            user_password=str(data.get("user_password", "")),
            courses=courses,
            interval_min=float(data.get("interval_min", INTERVAL_MIN)),
            interval_max=float(data.get("interval_max", INTERVAL_MAX)),
            pause_chance=float(data.get("pause_chance", PAUSE_CHANCE)),
            pause_min=float(data.get("pause_min", PAUSE_MIN)),
            pause_max=float(data.get("pause_max", PAUSE_MAX)),
        )


# ---------------------------------------------------------------------------
# 로깅 설정  (exe 터미널에 실시간 출력)
# ---------------------------------------------------------------------------
def setup_logger() -> logging.Logger:
    logger = logging.getLogger("sugang")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        h = logging.StreamHandler(sys.stdout)
        h.setFormatter(logging.Formatter("[%(asctime)s] %(message)s", "%H:%M:%S"))
        logger.addHandler(h)
    return logger


log = setup_logger()


# 색상 헬퍼 -----------------------------------------------------------------
def c_info(msg: str) -> str:      # 일반/조회 (청록)
    return f"{Fore.CYAN}{msg}{Style.RESET_ALL}"


def c_wait(msg: str) -> str:      # 대기/실패 (노랑)
    return f"{Fore.YELLOW}{msg}{Style.RESET_ALL}"


def c_ok(msg: str) -> str:        # 성공 (초록, 굵게)
    return f"{Style.BRIGHT}{Fore.GREEN}{msg}{Style.RESET_ALL}"


def c_err(msg: str) -> str:       # 오류 (빨강)
    return f"{Fore.RED}{msg}{Style.RESET_ALL}"


def c_step(msg: str) -> str:      # 단계 전환 (자홍)
    return f"{Style.BRIGHT}{Fore.MAGENTA}{msg}{Style.RESET_ALL}"


# ---------------------------------------------------------------------------
# 수강신청 클라이언트
# ---------------------------------------------------------------------------
class SugangClient:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        self.s = requests.Session()
        self.s.headers.update({
            "User-Agent": USER_AGENT,
            "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate, br",
        })

    # ---- 1. 로그인 --------------------------------------------------------
    def login(self) -> bool:
        """SSO 로그인 후 sugang.smu.ac.kr 세션 확보."""
        log.info("로그인 시도: %s", self.cfg.user_id)

        # (1) 로그인 페이지를 먼저 GET 하여 세션 쿠키 및 l_token 확보 시도
        l_token = self._fetch_l_token()

        # (2) Login.do POST  (비밀번호는 평문 전송 — 패킷 확인됨)
        payload = {
            "l_token": l_token,
            "user_timezone_offset": "-540",
            "pwdPolicy": "N",
            "user_code": "",
            "sid": "sugang",
            "user_id": self.cfg.user_id,
            "user_password": self.cfg.user_password,
            "saveIdIpt": "on",
            "user_id_auth": "",
            "motp_rdo": "",
        }
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Origin": SSO_HOST,
            "Referer": (f"{SSO_HOST}/svc/tk/Auth.do?ac=Y&RelayState="
                        f"{RELAY_STATE}&ifa=N&id=sugang&"),
        }
        resp = self.s.post(LOGIN_URL, data=payload, headers=headers,
                           allow_redirects=True, timeout=15)
        self._log_history("Login.do", resp)

        # (3) SSO 릴레이 페이지에 자동제출 폼이 있으면 끝까지 따라간다.
        resp = self._follow_sso_forms(resp)

        # (4) sugang 애플리케이션 세션 부트스트랩 — index.do 진입으로 세션 활성화
        self._bootstrap_sugang()

        # (5) 실제 인증 여부 확인
        ok = self._probe_authenticated()
        if ok:
            log.info(c_ok("✓ 로그인 성공 (sugang 애플리케이션 세션 활성화)"))
        else:
            log.info(c_err("✗ 로그인 후 sugang 세션이 아직 비활성 상태입니다. "
                           "SSO 체인 추가 단계가 필요할 수 있습니다."))
        return ok

    # --- SSO 체인 보조 -----------------------------------------------------
    def _log_history(self, tag: str, resp):
        """리다이렉트 체인을 진단용으로 출력."""
        try:
            chain = list(resp.history) + [resp]
            log.info(c_info("  [SSO] %s 리다이렉트 %d단계:"), tag, len(chain) - 1)
            for h in chain:
                loc = h.headers.get("Location", "")
                log.info("        %s %s%s", h.status_code, h.url[:90],
                         f"  → {loc[:70]}" if loc else "")
        except Exception:  # noqa: BLE001
            pass

    def _follow_sso_forms(self, resp, max_hops: int = 8):
        """
        SSO 릴레이 페이지(200 HTML)를 끝까지 따라간다. 다음 3가지를 자동 처리:
          1) 자동제출 <form> (SAML/eXSignOn hidden input POST/GET)
          2) <meta http-equiv="refresh" content="0;url=...">
          3) JS 리다이렉트 (location.href / location.replace / window.location)
        """
        import re
        from urllib.parse import urljoin
        for _ in range(max_hops):
            ctype = resp.headers.get("Content-Type", "")
            if "html" not in ctype.lower():
                break
            html = resp.text

            # 1) 자동제출 폼
            form = re.search(r"<form[^>]*>.*?</form>", html,
                             re.IGNORECASE | re.DOTALL)
            fields = {}
            if form:
                fhtml = form.group(0)
                fields = dict(re.findall(
                    r'<input[^>]*name=["\']([^"\']+)["\'][^>]*value=["\']([^"\']*)["\']',
                    fhtml, re.IGNORECASE))
            if fields:
                action = re.search(r'action=["\']([^"\']*)["\']', fhtml, re.IGNORECASE)
                action_url = urljoin(resp.url, action.group(1)) if action else resp.url
                method = re.search(r'method=["\']([^"\']*)["\']', fhtml, re.IGNORECASE)
                log.info(c_info("  [SSO] 릴레이 폼 자동 제출 → %s"), action_url[:80])
                if method and method.group(1).lower() == "get":
                    resp = self.s.get(action_url, params=fields, timeout=15)
                else:
                    resp = self.s.post(action_url, data=fields, timeout=15)
                self._log_history("SSO-form", resp)
                continue

            # 2) meta refresh  /  3) JS location 리다이렉트
            nxt = None
            m = re.search(r'http-equiv=["\']refresh["\'][^>]*content=["\'][^"\']*url=([^"\'>\s]+)',
                          html, re.IGNORECASE)
            if not m:
                m = re.search(r'(?:location\.href|location\.replace|window\.location(?:\.href)?)\s*'
                              r'(?:=|\()\s*["\']([^"\']+)["\']', html, re.IGNORECASE)
            if m:
                nxt = urljoin(resp.url, m.group(1))
            if not nxt:
                break
            log.info(c_info("  [SSO] 리다이렉트 추적 → %s"), nxt[:80])
            resp = self.s.get(nxt, timeout=15)
            self._log_history("SSO-redirect", resp)
        return resp

    def _bootstrap_sugang(self):
        """sugang 메인 진입으로 서버측 사용자 세션을 활성화한다."""
        for url in (f"{SUGANG_HOST}/index.do", f"{SUGANG_HOST}/"):
            try:
                r = self.s.get(url, timeout=15, allow_redirects=True)
                self._log_history(f"GET {url}", r)
            except Exception as e:  # noqa: BLE001
                log.info(c_wait("  [부트스트랩] %s 실패: %s"), url, e)

    def _probe_authenticated(self) -> bool:
        """
        가벼운 인증 확인. 전체 강의조회(list.do)를 호출해
        '세션 없음' 응답이 아니면 인증된 것으로 본다.
        """
        try:
            r = self.s.post(QUERY_URL,
                            data=self._build_query_body(Course("", "")),
                            headers={
                                "Content-Type":
                                    "application/x-www-form-urlencoded; charset=UTF-8",
                                "X-Requested-With": "XMLHttpRequest",
                                "Origin": SUGANG_HOST,
                                "Referer": f"{SUGANG_HOST}/index.do",
                            }, timeout=15)
            if "세션" in r.text and "존재" in r.text:
                return False
            return r.status_code == 200
        except Exception:  # noqa: BLE001
            return False

    def _fetch_l_token(self) -> str:
        """
        로그인 페이지에서 l_token(hidden) 값을 추출.
        - 페이지에 hidden input 으로 존재하면 그대로 사용.
        - 없으면 빈 문자열 (평문 비밀번호만으로 시도).
        """
        try:
            auth_url = (f"{SSO_HOST}/svc/tk/Auth.do?ac=Y&RelayState="
                        f"{RELAY_STATE}&ifa=N&id=sugang&")
            r = self.s.get(auth_url, timeout=10)
            import re
            m = re.search(r'name=["\']l_token["\']\s+value=["\']([^"\']*)["\']', r.text)
            if m:
                log.info("l_token 추출 성공")
                return m.group(1)
        except Exception as e:  # noqa: BLE001
            log.warning("l_token 추출 실패(무시하고 진행): %s", e)
        return ""

    def _has_sugang_session(self) -> bool:
        for c in self.s.cookies:
            if c.name == "JSESSIONID" and "sugang" in (c.domain or ""):
                return True
        # 도메인 정보가 없을 수 있으므로 sugang 접속으로 최종 확인
        try:
            r = self.s.get(f"{SUGANG_HOST}/index.do", timeout=10,
                           allow_redirects=True)
            return r.status_code == 200 and "login" not in r.url.lower()
        except Exception:  # noqa: BLE001
            return False

    # ---- 2. 조회 ----------------------------------------------------------
    def query(self, course: Course) -> dict:
        """
        학수번호/분반 강좌를 조회한다.
        반환: {"available": bool, "raw": <응답본문>}

        TODO: 아래 body 는 Packet.txt 의 list.do (카테고리 조회)를 기반으로 한다.
              실제 "학수번호로 조회" 패킷을 캡처하면 학수번호/분반 파라미터가
              포함된 body 로 교체할 것.
        """
        body = self._build_query_body(course)
        headers = {
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "Origin": SUGANG_HOST,
            "Referer": f"{SUGANG_HOST}/index.do",
            "X-Requested-With": "XMLHttpRequest",
        }
        r = self.s.post(QUERY_URL, data=body, headers=headers, timeout=10)
        text = r.text

        # 잔여 여석 판단:
        #  - 응답에 학수번호/분반이 존재하고 신청 가능 표시가 있으면 available
        #  - 정확한 판정 규칙은 실제 응답 포맷 확인 후 보정 필요 (TODO)
        available = self._is_available(text, course)
        return {"available": available, "raw": text, "status": r.status_code}

    def _build_query_body(self, course: Course) -> str:
        # Packet.txt list.do 파라미터를 기반으로 학수번호/분반을 주입.
        # 실제 "학수번호 조회" 파라미터명이 다르면 여기서 교체.
        params = {
            "_AUTH_MENU_KEY": "",
            "@d1#strCampusRcd": "CMN001.0001",
            "@d1#strSbjNo": course.sbj_no,      # 학수번호
            "@d1#strDclsNo": course.dcls_no,    # 분반
            "@d1#strTlsnAplyYn": "Y",
            "@d#": "@d1#",
            "@d1#": "dmParam",
            "@d1#tp": "dm",
        }
        return urlencode(params)

    def _is_available(self, text: str, course: Course) -> bool:
        # 임시 규칙: 응답 안에 학수번호가 있고, '마감/정원초과' 문구가 없으면 가능으로 간주.
        if course.sbj_no not in text:
            return False
        for closed in ("마감", "정원초과", "초과", "불가"):
            if closed in text:
                return False
        return True

    # ---- 3. 신청 (직접신청 API) ------------------------------------------
    def register(self, course: Course):
        """
        학수번호+분반 직접신청 API 호출. (Packet.txt: /UcrTlsn/tlsnAplyDirect.do)
        응답 JSON을 해석해 상태(ST_*)와 서버 메시지를 반환한다.
        반환: (status, message)
        """
        body = self._build_register_body(course)
        headers = {
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "Accept": "*/*",
            "Origin": SUGANG_HOST,
            "Referer": f"{SUGANG_HOST}/index.do",
            "X-Requested-With": "XMLHttpRequest",
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Dest": "empty",
        }
        try:
            r = self.s.post(REGISTER_URL, data=body, headers=headers, timeout=10)
        except Exception as e:  # noqa: BLE001
            return ST_ERROR, f"요청 오류: {e}"
        return self._parse_register(r.text)

    def _build_register_body(self, course: Course) -> str:
        # Packet.txt tlsnAplyDirect.do body 형식 그대로.
        #   @d1#strSbjNo = 학수번호,  @d1#strDivcls = 분반
        params = {
            "_AUTH_MENU_KEY": "",
            "@d1#strCampusRcd": "CMN001.0001",
            "@d1#strSbjNo": course.sbj_no,
            "@d1#strDivcls": course.dcls_no,
            "@d#": "@d1#",
            "@d1#": "dmParamTlsnAplyDirect",
            "@d1#tp": "dm",
        }
        return urlencode(params) + "&"

    @staticmethod
    def _parse_register(text: str):
        """
        직접신청 응답 JSON 판정.
          성공     : {"_METADATA_":{"strSuccssMsg":"...","success":true}}
          중복     : {"ERRMSGINFO":{"ERRMSG":"...중복되었습니다."...}}
          인원초과 : {"ERRMSGINFO":{"ERRMSG":"수강제한인원을 초과하였습니다."...}}
        """
        text = (text or "").strip()
        # 1) JSON 우선 파싱
        try:
            data = json.loads(text)
            meta = data.get("_METADATA_") if isinstance(data, dict) else None
            if isinstance(meta, dict) and meta.get("success") is True:
                return ST_SUCCESS, meta.get("strSuccssMsg", "신청 성공")
            err = data.get("ERRMSGINFO") if isinstance(data, dict) else None
            if isinstance(err, dict):
                msg = err.get("ERRMSG", "") or err.get("ERRCODE", "")
                if "중복" in msg:
                    return ST_DUPLICATE, msg
                if "초과" in msg or "제한인원" in msg:
                    return ST_FULL, msg
                return ST_FAIL, msg or "신청 실패"
        except (ValueError, TypeError):
            pass
        # 2) JSON이 아니거나 예상 밖 구조 → 문자열 기반 보조 판정
        if '"success":true' in text.replace(" ", "") or "되었습니다" in text:
            return ST_SUCCESS, "신청 성공(문자열 판정)"
        if "중복" in text:
            return ST_DUPLICATE, "중복(이미 신청)"
        if "초과" in text or "제한인원" in text:
            return ST_FULL, "인원 초과"
        return ST_FAIL, (text[:80] if text else "빈 응답")

    # ---- 4. 수강신청내역 검증 ---------------------------------------------
    def verify_registered(self, course: Course) -> bool:
        """
        '내 수강신청내역'을 조회하여 해당 학수번호/분반이 실제로 담겨 있는지 확인한다.
        -> 신청 응답과 무관하게, 내역에 존재하면 최종 성공으로 간주한다.

        TODO: VERIFY_URL / body 는 실제 '수강신청내역 조회' 패킷으로 교체.
        """
        body = self._build_verify_body()
        headers = {
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "Origin": SUGANG_HOST,
            "Referer": f"{SUGANG_HOST}/index.do",
            "X-Requested-With": "XMLHttpRequest",
        }
        try:
            r = self.s.post(VERIFY_URL, data=body, headers=headers, timeout=10)
        except Exception as e:  # noqa: BLE001
            log.info(c_wait("수강신청내역 조회 오류(무시): %s"), e)
            return False
        matched, reason = self._contains_course(r.text, course)
        log.info(c_info("    ↳ 내역 검증: %s (%s)"),
                 "존재함" if matched else "없음", reason)
        return matched

    def _build_verify_body(self) -> str:
        # 수강신청내역은 보통 파라미터 없이 로그인 세션 기준으로 내 목록을 반환.
        params = {
            "_AUTH_MENU_KEY": "",
            "@d1#strCampusRcd": "CMN001.0001",
            "@d#": "@d1#",
            "@d1#": "dmParam",
            "@d1#tp": "dm",
        }
        return urlencode(params)

    # ---- 검증 코어: 응답 포맷을 몰라도 동작하는 다중 전략 매처 -----------
    @classmethod
    def _contains_course(cls, text: str, course: Course):
        """
        수강신청내역 응답에 해당 강좌(학수번호+분반)가 존재하는지 판정.
        응답 포맷(JSON/XML/HTML/구분자 텍스트)을 모르는 상황을 대비해
        여러 전략을 순차 적용하고, (matched: bool, reason: str) 을 반환한다.

        핵심: 학수번호와 분반이 '같은 레코드(행)' 안에서 함께 나타나야 성공.
              (문서 전체에 각각 따로 존재하는 오탐을 방지)
        """
        if not text or not text.strip():
            return False, "빈 응답"

        sbj_set = course.sbj_variants()
        dcls_set = course.dcls_variants()

        # 학수번호가 문서 어디에도 없으면 즉시 실패 (빠른 종료)
        upper = text.upper()
        if not any(v in upper for v in sbj_set):
            return False, "학수번호 미발견"

        # 전략 1) JSON 구조 파싱 → 레코드 단위 필드 매칭 (가장 정확)
        try:
            data = json.loads(text)
            for rec in cls._iter_json_records(data):
                frag = " ".join(str(v) for v in rec.values()
                                if isinstance(v, (str, int, float)))
                if cls._fragment_matches(frag, sbj_set, dcls_set):
                    return True, "JSON 레코드 일치"
        except (ValueError, TypeError):
            pass  # JSON 아님 → 다음 전략

        # 전략 2) 행(레코드) 단위 근접 매칭
        #  응답을 '행'처럼 보이는 단위로 쪼갠 뒤, 한 행 안에서 학수번호+분반 동시 확인.
        for row in cls._split_rows(text):
            if cls._fragment_matches(row, sbj_set, dcls_set):
                return True, "행 단위 일치"

        # 전략 3) 분반 미지정이면 학수번호 존재만으로 성공
        if not dcls_set:
            return True, "학수번호 일치(분반 미지정)"

        return False, "학수번호는 있으나 같은 행에서 분반 불일치"

    @staticmethod
    def _iter_json_records(data):
        """중첩 JSON을 재귀적으로 순회하며 dict(레코드) 후보를 모두 yield."""
        stack = [data]
        while stack:
            cur = stack.pop()
            if isinstance(cur, dict):
                yield cur
                stack.extend(cur.values())
            elif isinstance(cur, (list, tuple)):
                stack.extend(cur)

    @staticmethod
    def _tokenize(s: str) -> set:
        """영숫자/한글 토큰 단위로 분할 (구분자·태그·공백 무시)."""
        import re
        return {t for t in re.split(r'[^0-9A-Za-z가-힣]+', s) if t}

    @classmethod
    def _fragment_matches(cls, fragment: str, sbj_set: set, dcls_set: set) -> bool:
        """
        하나의 '행/레코드' 조각 안에서 학수번호와 분반이 함께 있는지 판정.
          - 학수번호: 토큰 일치 또는 (길고 구체적이므로) 부분 포함 허용
          - 분반    : 반드시 '정확한 토큰'으로 일치해야 함
                     ('1' 이 'HAKS001' 안에 부분매칭되는 오탐 방지)
        """
        if not fragment:
            return False
        tokens = cls._tokenize(fragment)
        tokens_up = {t.upper() for t in tokens}
        up = fragment.upper()

        sbj_ok = any(s in tokens_up for s in sbj_set) \
            or any(s in up for s in sbj_set)
        if not sbj_ok:
            return False
        if not dcls_set:
            return True
        # 분반은 정확한 토큰 매칭만 인정
        return any(d in tokens for d in dcls_set)

    @staticmethod
    def _split_rows(text: str):
        """
        응답을 '행처럼 보이는' 단위로 분할한다.
        JSON 오브젝트 경계 '},{', 개행, HTML 행 태그(</tr>, cl-grid-row) 등을
        구분자로 사용해 레코드 단위 근접 매칭이 가능하도록 한다.
        """
        import re
        normalized = re.sub(r'</tr>|cl-grid-row|\},\s*\{|\r\n|\n', "\x00", text,
                            flags=re.IGNORECASE)
        for chunk in normalized.split("\x00"):
            chunk = chunk.strip()
            if chunk:
                yield chunk


# ---------------------------------------------------------------------------
# 사람처럼 보이는 대기
# ---------------------------------------------------------------------------
def human_sleep(cfg: Config, elapsed: float = 0.0):
    """
    다음 시도까지 사람처럼 랜덤하게 대기한다.
      - 기본: 0.5~2.0초 사이 랜덤 간격
      - 가끔(pause_chance 확률): 3~7초 잠깐 멈춤 (자리 비운 것처럼)
    elapsed(이번 요청에 걸린 시간)를 빼서 실제 체감 간격을 맞춘다.
    """
    base = random.uniform(cfg.interval_min, cfg.interval_max)
    if random.random() < cfg.pause_chance:
        extra = random.uniform(cfg.pause_min, cfg.pause_max)
        log.info(c_wait("    …잠깐 멈춤 (%.1f초, 사람처럼)"), base + extra)
        base += extra
    wait = max(0.0, base - elapsed)
    if wait:
        time.sleep(wait)


# ---------------------------------------------------------------------------
# 메인 루프 — 1차 잡을 때까지, 잡으면 2차로
# ---------------------------------------------------------------------------
def run(cfg: Config):
    client = SugangClient(cfg)

    if not client.login():
        log.info(c_wait("로그인 세션 확인이 안 됐지만, 실제 신청 응답을 보기 위해 "
                        "계속 진행합니다. (계속 '세션 없음'이면 SSO 단계 보강 필요)"))

    total = len(cfg.courses)
    log.info(c_info("총 %d개 희망 강좌 순차 신청 시작. "
                    "(간격 %.1f~%.1f초 랜덤 + 가끔 멈춤)"),
             total, cfg.interval_min, cfg.interval_max)

    secured = 0   # 확보한 강좌 수
    for idx, course in enumerate(cfg.courses, start=1):
        ordinal = f"{idx}차"
        log.info(c_step("===== %s 희망 강좌 [%s] 신청 시작 ====="),
                 ordinal, course.label())

        attempt = 0
        while True:
            attempt += 1
            loop_start = time.monotonic()

            # 직접신청 API 호출 (학수번호+분반 → 바로 신청)
            status, msg = client.register(course)

            if status == ST_SUCCESS:
                log.info(c_ok(">>> [%s] 강좌 [%s] 신청 성공! <<<  %s"),
                         ordinal, course.label(), msg)
                secured += 1
                break
            elif status == ST_DUPLICATE:
                log.info(c_ok("[%s] 강좌 [%s] 는 이미 신청되어 있습니다(중복). 확보로 처리."),
                         ordinal, course.label())
                secured += 1
                break
            elif status == ST_FULL:
                log.info(c_wait("[%s][시도 %d] 인원 초과 → 재시도  (%s)"),
                         ordinal, attempt, msg)
            elif status == ST_ERROR:
                log.info(c_err("[%s][시도 %d] 오류 → 재시도  (%s)"),
                         ordinal, attempt, msg)
            else:  # ST_FAIL
                log.info(c_wait("[%s][시도 %d] 신청 실패 → 재시도  (%s)"),
                         ordinal, attempt, msg)

            if MAX_ATTEMPTS and attempt >= MAX_ATTEMPTS:
                log.info(c_err("[%s] 최대 시도(%d) 도달, 다음 강좌로 넘어갑니다."),
                         ordinal, MAX_ATTEMPTS)
                break

            # 사람처럼 랜덤 대기
            human_sleep(cfg, elapsed=time.monotonic() - loop_start)

        # 강좌 확보 후 다음 차수 안내
        if secured and idx < total:
            log.info(c_step("%s 확보! %d차 강좌로 넘어갑니다."), ordinal, idx + 1)

    if secured >= total and total > 0:
        log.info(c_ok("★★★ 모든 희망 강좌(%d개) 수강신청 완료! ★★★"), total)
    else:
        log.info(c_info("종료 — 확보 %d / %d"), secured, total)


# ---------------------------------------------------------------------------
# 입력 / 진입점
# ---------------------------------------------------------------------------
def interactive_config() -> Config:
    print(c_step("=" * 50))
    print(c_step(" 상명대 학수번호 수강신청 매크로"))
    print(c_step("=" * 50))
    user_id = input("학번: ").strip()
    user_password = getpass.getpass("비밀번호: ").strip()

    # 1차, 2차 딱 2개만 입력받는다. (2차는 비워두면 1차만 진행)
    courses = []
    print(c_info("\n희망 강좌를 입력하세요. (1차 필수 / 2차 선택 — 비우려면 Enter)"))
    for n in (1, 2):
        label = "1차(필수)" if n == 1 else "2차(선택)"
        sbj = input(f"[{label}] 학수번호: ").strip()
        if not sbj:
            if n == 1:
                print(c_err("[!] 1차 학수번호는 필수입니다. 종료합니다."))
                sys.exit(1)
            break  # 2차는 생략 가능
        dcls = input(f"[{label}] 분반: ").strip()
        courses.append(Course(sbj, dcls))

    return Config(user_id=user_id, user_password=user_password, courses=courses)


def main():
    parser = argparse.ArgumentParser(description="상명대 학수번호 수강신청 매크로")
    parser.add_argument("-c", "--config", help="config.json 경로 (미지정 시 직접 입력)")
    parser.add_argument("--min", type=float, help="최소 요청 간격(초). 기본 0.5")
    parser.add_argument("--max", type=float, help="최대 요청 간격(초). 기본 2.0")
    args = parser.parse_args()

    if args.config:
        cfg = Config.load(Path(args.config))
    else:
        cfg = interactive_config()

    if args.min is not None:
        cfg.interval_min = args.min
    if args.max is not None:
        cfg.interval_max = args.max
    if cfg.interval_max < cfg.interval_min:
        cfg.interval_max = cfg.interval_min

    try:
        run(cfg)
    except KeyboardInterrupt:
        log.info(c_wait("사용자 중단(Ctrl+C). 종료합니다."))


def _pause_on_exit():
    """exe 더블클릭 실행 시 창이 즉시 닫히지 않도록 대기."""
    try:
        input("\n종료하려면 Enter 키를 누르세요...")
    except (EOFError, KeyboardInterrupt):
        pass


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001  (더블클릭 시 예외로 창이 닫히는 것 방지)
        log.error("예상치 못한 오류: %s", e)
    finally:
        _pause_on_exit()
