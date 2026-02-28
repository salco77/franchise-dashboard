# 프랜차이즈 매출 관리 시스템 - 사용 가이드

## 시스템 구성

```
franchise_system/
├── config.py              # 설정 및 계정 정보 관리
├── database.py            # SQLite DB 관리
├── main.py                # 메인 실행 모듈
├── dashboard.html         # 인터랙티브 대시보드
├── requirements.txt       # 필수 패키지
├── GUIDE.md               # 이 가이드
├── scrapers/              # 플랫폼별 스크래퍼
│   ├── base_scraper.py    # 기본 스크래퍼 (Playwright 기반)
│   ├── smartro_scraper.py # 스마트로 POS
│   ├── toss_scraper.py    # 토스플레이스
│   ├── delivery_scraper.py # 배민/요기요/쿠팡이츠
│   └── edi_scraper.py     # 파이서브/유니온/현대EDI/롯데/네이버페이
├── analysis/              # 분석 모듈
│   └── analyzer.py        # KPI, 트렌드, 인사이트 엔진
├── data/                  # DB 및 분석 데이터
├── logs/                  # 크롤링 로그
└── exports/               # 내보내기 파일
```

## 빠른 시작

### 1. 설치

```bash
pip install -r requirements.txt
playwright install chromium
```

### 2. 초기화 (샘플 데이터 포함)

```bash
python main.py init --sample
```

### 3. 대시보드 확인

`dashboard.html` 파일을 브라우저에서 열기

## 명령어 사용법

### 크롤링 실행

```bash
# 전체 플랫폼 크롤링 (최근 30일)
python main.py crawl

# 특정 기간 지정
python main.py crawl --start 2026-01-01 --end 2026-01-31

# 특정 플랫폼만
python main.py crawl --platform 배달의민족

# 특정 브랜드만
python main.py crawl --brand 시나본

# 브라우저 표시 모드 (디버깅)
python main.py crawl --visible
```

### CSV 데이터 직접 임포트

```bash
python main.py import --file data.csv --platform 스마트로 --brand 시나본 --store 양천구청점
```

CSV 형식: 날짜, 매출액, 건수, 카드매출, 현금매출, 배달매출

### 설정 관리

```bash
# 현재 설정 확인
python main.py config --show

# 수집 스케줄 변경
python main.py config --schedule daily --time 06:00
python main.py config --schedule weekly --day monday --time 07:00
```

## 대시보드 기능

대시보드(dashboard.html)에서 제공하는 기능:

- **KPI 카드**: 총매출, 주문수, 운영매장, 일평균매출, 순매출, 환불액
- **AI 인사이트**: 매출 트렌드, 영업 패턴, 채널 분석 자동 도출
- **일별 매출 트렌드**: 매출액 + 주문수 복합 차트
- **브랜드별 매출**: 시나본 vs 라떼킹 비중 비교
- **플랫폼별 매출**: POS/배달/EDI 채널별 매출 비교
- **요일별 패턴**: 요일에 따른 매출 변동 패턴
- **월별 추이**: 월간 매출 추이 및 일평균 비교
- **매장 랭킹**: 정렬 가능한 매장별 상세 성과표

필터: 브랜드, 기간(7/30/90일), 채널(POS/배달/EDI)

## 연동 플랫폼 목록

| # | 플랫폼 | 유형 | 브랜드 |
|---|--------|------|--------|
| 1 | 스마트로 | POS | 시나본/라떼킹 |
| 2 | 토스플레이스 | POS | 라떼킹 |
| 3 | 파이서브(퍼스트포스) | POS | 시나본 |
| 4 | 이지포스 | POS | 라떼킹 |
| 5 | 유니온소프트 | POS | 라떼킹 |
| 6 | 현대EDI | EDI | 시나본 |
| 7 | 롯데백화점 | EDI | 시나본 |
| 8 | 네이버페이 | POS | 라떼킹 |
| 9 | 배달의민족 | 배달 | 시나본/라떼킹 |
| 10 | 요기요 | 배달 | 라떼킹 |
| 11 | 쿠팡이츠 | 배달 | 시나본/라떼킹 |

## 주의사항

- 각 플랫폼의 웹 UI가 업데이트되면 스크래퍼 셀렉터 수정이 필요할 수 있습니다
- 일부 플랫폼(네이버, 토스)은 2단계 인증이 필요할 수 있습니다
- 크롤링 시 서버 부담을 줄이기 위해 요청 간격(기본 2초)을 유지하세요
- `logs/` 폴더에서 크롤링 실행 로그와 에러 스크린샷을 확인할 수 있습니다
