# 상명대 학수번호 수강신청 매크로

`Packet.txt` 분석을 기반으로 만든 수강신청 자동화 도구입니다.
본인 계정으로 본인 수강신청을 자동화하는 용도로만 사용하세요.

## 동작 흐름

1. **로그인** — `POST smsso.smu.ac.kr/Login.do` → SSO 리다이렉트 → `sugang.smu.ac.kr` 세션 확보
2. **직접신청 루프** — 각 희망 강좌에 대해
   - `POST /UcrTlsn/tlsnAplyDirect.do` 에 **학수번호(`strSbjNo`) + 분반(`strDivcls`)** 을 넣어 바로 신청
   - 응답 JSON으로 결과 즉시 판정
     - `success:true` → **신청 성공** → 다음 차수
     - `...중복되었습니다.` → **이미 확보(중복)** → 다음 차수
     - `수강제한인원을 초과하였습니다.` → **인원 초과** → 계속 재시도
3. **1차를 잡으면 자동으로 2차로 전환**, 진행 상황을 **컬러 로그**로 실시간 출력
   - 대기/실패(노랑) · 시도(청록) · 성공(초록) · 오류(빨강) · 단계전환(자홍)

> 입력은 **1차(필수) / 2차(선택)** 두 개만 받습니다. 2차는 비우면 1차만 진행합니다.

## 사람처럼 보이는 요청 간격

봇처럼 정확히 1초 간격으로 보내지 않고, 사람이 직접 누르는 것처럼 요청합니다.

- 매 시도마다 **0.5 ~ 2.0초 랜덤 간격**
- 가끔(`pause_chance`, 기본 8% 확률) **3 ~ 7초 잠깐 멈춤** (자리 비운 것처럼)
- config 또는 실행 옵션으로 조절: `--min 0.5 --max 2.0`

| 설정 | 의미 | 기본 |
|---|---|---|
| `interval_min` / `interval_max` | 시도 간 랜덤 간격 범위(초) | 0.5 / 2.0 |
| `pause_chance` | 잠깐 멈춤 발생 확률 | 0.08 |
| `pause_min` / `pause_max` | 멈춤 시간 범위(초) | 3.0 / 7.0 |

## 사용법

### 1) 직접 입력 실행
```bash
pip install -r requirements.txt
python sugang_macro.py
```
학번 → 비밀번호 → 희망 강좌(학수번호/분반)를 우선순위 순으로 입력합니다.

### 2) config 파일 실행
`config.example.json` 을 `config.json` 으로 복사 후 값을 채우고:
```bash
python sugang_macro.py -c config.json
```

### 3) exe 빌드 (누구나 실행)
```bash
build.bat
```
→ `dist\sugang_macro.exe` 생성. 더블클릭 또는 터미널에서 실행.

## 참고: 신청 판정 근거

신청은 `tlsnAplyDirect.do` **단일 호출**로 끝나며, 서버 응답 JSON이 곧 결과입니다
(`SugangClient._parse_register`). 별도 조회/검증 단계가 없어 빠릅니다.

- 성공 예: `{"_METADATA_":{"strSuccssMsg":"...되었습니다.","success":true}}`
- 중복 예: `{"ERRMSGINFO":{"ERRMSG":"...중복되었습니다."...}}`
- 초과 예: `{"ERRMSGINFO":{"ERRMSG":"수강제한인원을 초과하였습니다."...}}`

> 로그인 `l_token` 은 로그인 페이지에서 자동 추출을 시도합니다(`_fetch_l_token`).
> 만약 로그인이 실패하면 `l_token` 이 JS로 동적 생성되는 경우이므로 알려주세요.
>
> `verify_registered`(수강신청내역 HTML 대조) 는 검증용 유틸로 남겨뒀으며,
> 실제 수강신청내역 endpoint 를 캡처하면 이중 검증에 사용할 수 있습니다.

## 설정 값

- `interval` : 요청 주기(초). 기본 1.0 (서버 부하를 고려해 1초 이상 권장)
- `courses`  : 우선순위 순 희망 강좌 목록
