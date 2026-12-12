# AI 튜터 (음성 · 이미지 기반 학습 대시보드)

> 사진을 찍어서 올리거나 목소리로 질문하면, AI 튜터가 힌트와 해설을 알려 주고 비슷한 유형의 퀴즈까지 만들어 주는 학습 도우미입니다

---

## 주요 기능
1. 하나의 채팅창에서 텍스트·사진·음성으로 질문 (새 문제를 텍스트로 보내도 자동으로 새 문제로 인식)
2. 단계별 AI 해설 (힌트 / 풀이 방향 / 해설)
3. 유사 퀴즈 생성: 4지선다로 풀고 바로 채점, 해설 확인
4. 학습 대시보드: 푼 문제 수, 스스로 푼 비율, 퀴즈 정답률, 개념별 현황, 가장 약한 개념
5. 오답노트: 틀린 퀴즈를 다시 풀어 맞히면 해결 처리

학습 기록은 `data/history.json`에 저장됩니다. (`TUTOR_HISTORY_PATH` 환경변수로 위치 변경 가능, git에는 올리지 않음)

## 필요 패키지

**Python 3.12**가 필요합니다. `streamlit==1.67.0`은 Python 3.11 미만(수업용 3.10 conda 환경 등)에 설치되지 않습니다.

```powershell
# 가상환경 생성 (Windows: py 런처로 3.12 지정)
py -3.12 -m venv .venv

# 가상환경 생성 (macOS / Linux)
python3.12 -m venv .venv

# 가상환경 활성화 (Windows PowerShell)
.venv\Scripts\Activate.ps1

# 가상환경 활성화 (macOS / Linux)
source .venv/bin/activate

# 패키지 설치
pip install -r requirements.txt

# 환경변수 설정: .env.example을 .env로 복사한 뒤 OPENAI_API_KEY 입력
copy .env.example .env      # macOS / Linux: cp .env.example .env

# 실행
streamlit run app.py
```

- OpenAI 계정에 크레딧이 없으면 모든 요청이 실패하고 화면에 "OpenAI 사용 한도를 모두 사용했습니다."가 표시됩니다. [결제 설정](https://platform.openai.com/settings/organization/billing/)에서 잔액을 확인하세요.

---

## 폴더 구조

```
tutor_agent/
├── .env                  # API 키 (git에 올리지 않음)
├── .env.example          # .env 작성 예시
├── .gitignore            
├── requirements.txt      # 필요 패키지 목록            
├── README.md             
├── AGENTS.md             
├── app.py                # 웹 화면 (튜터 대화)
├── pages/
│   └── dashboard.py      # 웹 화면 (학습 대시보드·오답노트)
├── .streamlit/
│   └── config.toml       # 사이드바 메뉴 설정
├── prompts.py            # 튜터의 말투·규칙 프롬프트
├── data/                 # 학습 기록 (자동 생성, git 제외)
└── modules/             
    ├── client.py         # OpenAI 클라이언트 생성 및 공유
    ├── llm.py            # 질문·답변 생성
    ├── vision.py         # 이미지 분석
    ├── stt.py            # 음성 인식
    ├── quiz.py           # 유사 퀴즈 생성 (4지선다)
    ├── analyzer.py       # 문제 과목·개념 분류, 새 문제 판단
    ├── history.py        # 학습 기록 저장·통계
    └── latex.py          # 수식 표기(\(...\) → $...$) 정리
```

---

## 비고

- 사진 분석은 정확도를 고려해 `gpt-4o`를 사용합니다
- 일반 대화·퀴즈 생성·문제 분류는 `gpt-4o-mini`를 사용합니다