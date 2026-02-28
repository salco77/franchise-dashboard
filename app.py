"""
프랜차이즈 매출 관리 시스템 - FastAPI 웹 서버
Railway.app 배포용 웹 서비스
"""
import os
import json
import random
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Request, Query
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

# 환경 변수에서 설정 로드
BASE_DIR = Path(__file__).parent
DATA_DIR = Path(os.environ.get("DATA_DIR", str(BASE_DIR / "data")))
DB_FILE = os.environ.get("DB_FILE", "franchise_sales.db")

# config 모듈의 경로를 환경에 맞게 오버라이드
import config as cfg
cfg.DB_PATH = DATA_DIR / DB_FILE
cfg.DATA_DIR = DATA_DIR

from database import init_database, get_connection, get_or_create_store, get_or_create_platform, insert_daily_sales
from analysis.analyzer import FranchiseAnalyzer

# ─── FastAPI 앱 생성 ───
app = FastAPI(
    title="프랜차이즈 매출 관리 시스템",
    description="프랜차이즈 사업 매출 데이터를 분석하고 인사이트를 제공하는 대시보드",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── 시작 시 DB 초기화 ───
@app.on_event("startup")
async def startup():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    init_database()
    # DB에 데이터가 없으면 샘플 데이터 생성
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) as cnt FROM daily_sales")
    count = cur.fetchone()["cnt"]
    conn.close()
    if count == 0:
        print("📊 초기 샘플 데이터 생성 중...")
        _generate_sample_data()
        print("✅ 샘플 데이터 생성 완료")


def _generate_sample_data():
    """테스트/데모용 샘플 데이터 생성"""
    brands_stores = {
        "시나본": ["양천구청점", "홈플러스아시아드점", "서면데시앙점", "속초동명점", "밀락더마켓"],
        "라떼킹": ["성수점", "명동점", "대화역점", "옥길점", "평택모곡점", "안암점", "학동점", "천안백석이마트점"],
    }
    platforms = {
        "스마트로": "pos", "토스플레이스": "pos", "배달의민족": "delivery",
        "요기요": "delivery", "쿠팡이츠": "delivery", "현대EDI": "edi",
        "롯데백화점": "edi", "네이버페이": "pos",
    }
    conn = get_connection()
    random.seed(42)
    for brand, stores in brands_stores.items():
        for store in stores:
            store_id = get_or_create_store(brand, store, conn)
            selected = random.sample(list(platforms.items()), min(3, len(platforms)))
            for plat_name, plat_type in selected:
                platform_id = get_or_create_platform(plat_name, plat_type, "", conn)
                base_sales = random.randint(200000, 2000000)
                for i in range(90):
                    d = date.today() - timedelta(days=i)
                    day_factor = 1.3 if d.weekday() >= 5 else 1.0
                    daily_sales = int(base_sales * day_factor * random.uniform(0.7, 1.4))
                    orders = max(1, daily_sales // random.randint(8000, 25000))
                    card_ratio = random.uniform(0.6, 0.85)
                    data = {
                        "total_sales": daily_sales,
                        "total_orders": orders,
                        "card_sales": int(daily_sales * card_ratio),
                        "cash_sales": int(daily_sales * (1 - card_ratio)),
                        "delivery_sales": int(daily_sales * random.uniform(0, 0.4)) if plat_type == "delivery" else 0,
                        "avg_order_value": daily_sales // max(orders, 1),
                        "refund_amount": int(daily_sales * random.uniform(0, 0.03)),
                        "net_sales": int(daily_sales * random.uniform(0.92, 0.98)),
                    }
                    insert_daily_sales(store_id, platform_id, d.strftime("%Y-%m-%d"), data, conn)
    conn.close()


# ─── 대시보드 페이지 ───
@app.get("/", response_class=HTMLResponse)
async def dashboard_page():
    """메인 대시보드 페이지"""
    html_path = BASE_DIR / "dashboard.html"
    if html_path.exists():
        content = html_path.read_text(encoding="utf-8")
        # 대시보드 데이터를 HTML에 주입
        dashboard_data = _get_dashboard_data()
        inject_script = f"""
<script>
window.addEventListener('DOMContentLoaded', function() {{
    window.dashboardData = {json.dumps(dashboard_data, ensure_ascii=False, default=str)};
    if (typeof renderDashboard === 'function') {{
        renderDashboard(window.dashboardData);
    }}
}});
</script>
</body>"""
        content = content.replace("</body>", inject_script)
        return HTMLResponse(content=content)
    return HTMLResponse(content="<h1>Dashboard HTML not found</h1>", status_code=404)


# ─── API 엔드포인트 ───
@app.get("/api/overview")
async def api_overview(days: int = Query(30, ge=1, le=365)):
    """전체 현황 요약 API"""
    analyzer = FranchiseAnalyzer()
    result = analyzer.get_overview(days)
    analyzer.close()
    return JSONResponse(content=result)


@app.get("/api/brands")
async def api_brands(days: int = Query(30, ge=1, le=365)):
    """브랜드별 분석 API"""
    analyzer = FranchiseAnalyzer()
    result = analyzer.get_brand_analysis(days)
    analyzer.close()
    return JSONResponse(content=result)


@app.get("/api/stores")
async def api_stores(days: int = Query(30, ge=1, le=365), limit: int = Query(20, ge=1, le=100)):
    """매장별 랭킹 API"""
    analyzer = FranchiseAnalyzer()
    result = analyzer.get_store_ranking(days, limit)
    analyzer.close()
    return JSONResponse(content=result)


@app.get("/api/daily-trend")
async def api_daily_trend(days: int = Query(30, ge=1, le=365), brand: Optional[str] = None):
    """일별 트렌드 API"""
    analyzer = FranchiseAnalyzer()
    result = analyzer.get_daily_trend(days, brand)
    analyzer.close()
    return JSONResponse(content=result)


@app.get("/api/weekday-pattern")
async def api_weekday_pattern(days: int = Query(90, ge=1, le=365)):
    """요일별 패턴 API"""
    analyzer = FranchiseAnalyzer()
    result = analyzer.get_weekday_pattern(days)
    analyzer.close()
    return JSONResponse(content=result)


@app.get("/api/platforms")
async def api_platforms(days: int = Query(30, ge=1, le=365)):
    """플랫폼별 분석 API"""
    analyzer = FranchiseAnalyzer()
    result = analyzer.get_platform_analysis(days)
    analyzer.close()
    return JSONResponse(content=result)


@app.get("/api/monthly-trend")
async def api_monthly_trend(months: int = Query(12, ge=1, le=36)):
    """월별 추이 API"""
    analyzer = FranchiseAnalyzer()
    result = analyzer.get_monthly_trend(months)
    analyzer.close()
    return JSONResponse(content=result)


@app.get("/api/insights")
async def api_insights(days: int = Query(30, ge=1, le=365)):
    """자동 인사이트 API"""
    analyzer = FranchiseAnalyzer()
    result = analyzer.generate_insights(days)
    analyzer.close()
    return JSONResponse(content=result)


@app.get("/api/crawl-status")
async def api_crawl_status(days: int = Query(7, ge=1, le=30)):
    """크롤링 현황 API"""
    analyzer = FranchiseAnalyzer()
    result = analyzer.get_crawl_status(days)
    analyzer.close()
    return JSONResponse(content=result)


@app.get("/api/dashboard-data")
async def api_dashboard_data():
    """대시보드 전체 데이터 (한번에 조회)"""
    return JSONResponse(content=_get_dashboard_data())


def _get_dashboard_data() -> dict:
    """대시보드 전체 데이터를 한 번에 생성"""
    from datetime import datetime
    analyzer = FranchiseAnalyzer()
    data = {
        "generated_at": datetime.now().isoformat(),
        "overview": analyzer.get_overview(30),
        "brand_analysis": analyzer.get_brand_analysis(30),
        "store_ranking": analyzer.get_store_ranking(30, 20),
        "daily_trend": analyzer.get_daily_trend(30),
        "weekly_trend": analyzer.get_daily_trend(7),
        "weekday_pattern": analyzer.get_weekday_pattern(90),
        "platform_analysis": analyzer.get_platform_analysis(30),
        "monthly_trend": analyzer.get_monthly_trend(12),
        "insights": analyzer.generate_insights(30),
        "crawl_status": analyzer.get_crawl_status(7),
    }
    analyzer.close()
    return data


@app.get("/health")
async def health_check():
    """Railway 헬스체크용"""
    return {"status": "ok", "service": "franchise-dashboard"}
