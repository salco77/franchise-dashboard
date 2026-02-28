FROM python:3.10-slim

WORKDIR /app

# 시스템 의존성
RUN apt-get update && apt-get install -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# Python 패키지 설치
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Playwright 브라우저 설치 (크롤링 기능용)
RUN playwright install chromium --with-deps || true

# 소스 코드 복사
COPY . .

# 데이터 디렉토리 생성
RUN mkdir -p data logs exports screenshots

# 포트 설정
EXPOSE 8000

# 서버 시작
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
