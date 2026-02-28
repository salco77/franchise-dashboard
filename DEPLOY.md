# 배포 가이드: GitHub + Railway.app

## 1단계: GitHub 리포지토리 생성 및 푸시

### 방법 A: GitHub 웹에서 생성 후 푸시

1. **GitHub에서 새 리포지토리 생성:**
   - https://github.com/new 접속
   - Repository name: `franchise-dashboard`
   - Visibility: Private (권장)
   - "Create repository" 클릭

2. **로컬에서 푸시:**
   ```bash
   cd franchise_system
   git remote add origin https://github.com/YOUR_USERNAME/franchise-dashboard.git
   git push -u origin main
   ```

### 방법 B: GitHub CLI 사용

```bash
# GitHub CLI 설치 (Mac)
brew install gh

# 로그인
gh auth login

# 리포지토리 생성 + 푸시
cd franchise_system
gh repo create franchise-dashboard --private --source=. --push
```

---

## 2단계: Railway.app 배포

### 방법 A: 웹 대시보드에서 배포 (가장 간단)

1. **Railway 가입/로그인:**
   - https://railway.app 접속
   - GitHub 계정으로 로그인

2. **새 프로젝트 생성:**
   - "New Project" 클릭
   - "Deploy from GitHub repo" 선택
   - `franchise-dashboard` 리포지토리 선택

3. **환경 변수 설정 (Settings → Variables):**
   ```
   PORT=8000
   DATA_DIR=/app/data
   DB_FILE=franchise_sales.db
   ```

4. **배포 자동 시작!**
   - Railway가 자동으로 빌드 및 배포
   - 완료 후 `*.railway.app` URL이 생성됨

### 방법 B: Railway CLI 사용

```bash
# Railway CLI 설치
npm install -g @railway/cli

# 로그인
railway login

# 새 프로젝트 생성
railway init

# 환경 변수 설정
railway variables set PORT=8000
railway variables set DATA_DIR=/app/data

# 배포
railway up

# 도메인 확인
railway domain
```

---

## 3단계: 배포 확인

배포가 완료되면 생성된 URL에서 확인합니다:

```
https://franchise-dashboard-production.up.railway.app/
```

### 주요 확인 항목

1. **대시보드 페이지:** `https://YOUR_URL/`
2. **헬스체크:** `https://YOUR_URL/health`
3. **API 테스트:** `https://YOUR_URL/api/overview`

---

## 4단계: 커스텀 도메인 (선택)

Railway Settings → Domains에서 커스텀 도메인을 추가할 수 있습니다:

1. "Generate Domain" 또는 "Custom Domain" 클릭
2. 커스텀 도메인 사용 시 DNS에 CNAME 레코드 추가

---

## 자동 배포 설정

GitHub에 코드를 푸시하면 Railway가 자동으로 재배포합니다.

```bash
# 코드 수정 후 배포
git add -A
git commit -m "Update dashboard"
git push origin main
# → Railway 자동 재빌드 & 재배포
```

---

## 비용 참고

Railway 무료 플랜:
- 월 $5 크레딧 무료 제공
- 소규모 프로젝트에 충분
- 유료 플랜: 월 $5~(사용량 기반)

---

## 문제 해결

### 빌드 실패
- `railway logs`로 빌드 로그 확인
- `requirements.txt` 패키지 호환성 확인

### DB 초기화
- 첫 배포 시 샘플 데이터가 자동 생성됩니다
- Railway 재배포 시 SQLite DB가 초기화될 수 있음 → 영구 볼륨 설정 권장

### 영구 볼륨 설정 (데이터 유지)
Railway Settings → Volumes에서:
- Mount path: `/app/data`
- 이렇게 하면 재배포 시에도 DB 데이터가 유지됩니다
