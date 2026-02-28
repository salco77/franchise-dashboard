# 🏪 프랜차이즈 매출 관리 시스템

> 프랜차이즈 사업(시나본/라떼킹) 매출 데이터를 자동 수집, 분석, 시각화하는 통합 대시보드 시스템

## 주요 기능

- **자동 데이터 수집**: 11개 플랫폼(POS/EDI/배달)에서 매출 데이터 자동 크롤링
- **실시간 대시보드**: KPI 카드, 차트, 매장 랭킹을 한눈에 확인
- **AI 인사이트**: 매출 트렌드, 요일 패턴, 채널 분석 자동 도출
- **REST API**: 모든 분석 데이터를 JSON API로 제공
- **Railway 배포**: 원클릭 클라우드 배포 지원

## 기술 스택

| 영역 | 기술 |
|------|------|
| Backend | Python, FastAPI, SQLite |
| Frontend | HTML, CSS, Chart.js |
| 크롤링 | Playwright (Chromium) |
| 배포 | Docker, Railway.app |

## 빠른 시작

### 로컬 실행

```bash
# 1. 패키지 설치
pip install -r requirements.txt

# 2. 웹 서버 시작 (샘플 데이터 자동 생성)
uvicorn app:app --host 0.0.0.0 --port 8000

# 3. 브라우저에서 접속
# http://localhost:8000
```

### Railway 배포

[![Deploy on Railway](https://railway.com/button.svg)](https://railway.com/template)

```bash
# Railway CLI 사용
railway login
railway init
railway up
```

## API 엔드포인트

| Endpoint | 설명 |
|----------|------|
| `GET /` | 대시보드 HTML |
| `GET /api/overview?days=30` | 전체 현황 요약 |
| `GET /api/brands?days=30` | 브랜드별 분석 |
| `GET /api/stores?days=30&limit=20` | 매장별 랭킹 |
| `GET /api/daily-trend?days=30` | 일별 트렌드 |
| `GET /api/weekday-pattern?days=90` | 요일별 패턴 |
| `GET /api/platforms?days=30` | 플랫폼별 분석 |
| `GET /api/monthly-trend?months=12` | 월별 추이 |
| `GET /api/insights?days=30` | AI 인사이트 |
| `GET /api/dashboard-data` | 전체 데이터 (한번에) |
| `GET /health` | 헬스체크 |

## 프로젝트 구조

```
franchise_system/
├── app.py                 # FastAPI 웹 서버
├── config.py              # 설정 및 계정 파서
├── database.py            # SQLite DB 관리
├── main.py                # CLI 실행 모듈
├── dashboard.html         # 대시보드 UI
├── scrapers/              # 플랫폼별 크롤러
│   ├── base_scraper.py    # Playwright 기반 베이스
│   ├── smartro_scraper.py # 스마트로 POS
│   ├── toss_scraper.py    # 토스플레이스
│   ├── delivery_scraper.py # 배민/요기요/쿠팡이츠
│   └── edi_scraper.py     # EDI/POS 6개 플랫폼
├── analysis/
│   └── analyzer.py        # KPI/트렌드/인사이트 엔진
├── Dockerfile             # Docker 빌드
├── Procfile               # Railway/Heroku
├── railway.toml           # Railway 설정
└── requirements.txt       # 의존성
```

## 연동 플랫폼 (11개)

| 유형 | 플랫폼 |
|------|--------|
| POS | 스마트로, 토스플레이스, 파이서브, 이지포스, 유니온소프트, 네이버페이 |
| EDI | 현대EDI, 롯데백화점 |
| 배달 | 배달의민족, 요기요, 쿠팡이츠 |

## 환경 변수

| 변수 | 기본값 | 설명 |
|------|--------|------|
| `PORT` | 8000 | 서버 포트 |
| `DATA_DIR` | ./data | DB 저장 경로 |
| `DB_FILE` | franchise_sales.db | DB 파일명 |

## CLI 명령어

```bash
# DB 초기화 + 샘플 데이터
python main.py init --sample

# 크롤링 실행
python main.py crawl --start 2026-01-01 --end 2026-01-31

# 특정 플랫폼/브랜드만
python main.py crawl --platform 배달의민족 --brand 시나본

# CSV 수동 임포트
python main.py import --file data.csv --platform 스마트로 --brand 시나본 --store 양천구청점

# 설정 관리
python main.py config --show
python main.py config --schedule daily --time 06:00
```

## License

Private - Internal Use Only
