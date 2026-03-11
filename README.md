# K-MOOC 자동화 매크로

> K-MOOC 강의 자동 수강 매크로입니다.

---

## 📁 사전 준비



### 🔐 `.env` 파일 설정




프로젝트 디렉토리에 `.env` 파일을 생성하고 아래 내용을 입력.

<img width="218" height="181" alt="image" src="https://github.com/user-attachments/assets/df963f79-2d6b-4441-8933-176b1ccd6ef0" />

```env
KMOOCMAIL=KMOOC= 이메일
KMOOCPASSWORD= 비밀번호
```



<img width="467" height="152" alt="image" src="https://github.com/user-attachments/assets/68efd043-fc43-4aca-8111-5b09324479b3" />

### ⚙️ 코드 내부 설정




`메크로.py` 파일 내에서 아래 변수를 본인의 강좌명으로 변경.
```python
target_course_name = "강좌 이름 전체"
```

<img width="623" height="102" alt="image" src="https://github.com/user-attachments/assets/41210837-fbf0-4163-8407-cb0abdffc228" />


---

## 🚀 설치 및 실행 방법

### 1️⃣ VS Code 설치

[https://code.visualstudio.com](https://code.visualstudio.com) 에서 VS Code를 다운로드하여 설치합니다.

---

### 2️⃣ 레포지토리 클론

1. VS Code를 실행
2. 단축키 `Ctrl + Shift + P` 눌러 검색창을 연다.
3. `Git: Clone` 을 검색.
4. 아래 URL을 입력:
```
https://github.com/Gjuni/Macro.git
```

<img width="772" height="487" alt="image" src="https://github.com/user-attachments/assets/fc5961fd-5627-4bbf-980f-6b44b437fb24" />

<img width="433" height="142" alt="{4F32B949-B7AD-4477-944A-B79B3BCCBD48}" src="https://github.com/user-attachments/assets/7ba89ebe-8ec1-4a25-86fc-88f5ce4bfe0f" />


---

### 3️⃣ Python 설치

[https://www.python.org](https://www.python.org) 에서 **최신 버전**의 Python을 설치.

> ⚠️ 설치 시 **"Add Python to PATH"** 옵션을 반드시 체크!

---

### 4️⃣ 가상환경 설정
```bash
# 가상환경 생성
py -m venv venv
```
```bash
# 가상환경 활성화 (Mac / Linux)
source venv/bin/activate

# 가상환경 활성화 (Windows)
source venv/Scripts/activate
```

<img width="640" height="70" alt="{ADC2E8C1-D494-4C15-B090-DD22ECA20F31}" src="https://github.com/user-attachments/assets/8fb3677e-8837-4367-b19d-4259870c8cff" />

**(venv)** DESKTOP-NAME /... (main)
이면 정상


---

### 5️⃣ 패키지 설치
```bash
pip install selenium && pip install python-dotenv
```

---

### 6️⃣ 매크로 실행

K-MOOC ([https://www.kmooc.kr](https://www.kmooc.kr)) 에 접속이 가능한 상태에서 아래 명령어를 실행.
```bash
py 메크로.py
```

---

## ✅ 완료

정상적으로 실행되면 매크로가 자동으로 강의를 수강. 🎉
