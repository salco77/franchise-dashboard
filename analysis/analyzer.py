"""
프랜차이즈 매출 분석 엔진
DB 데이터를 기반으로 핵심 KPI, 트렌드, 인사이트를 도출합니다.
"""
import json
import sqlite3
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))
from database import get_connection


class FranchiseAnalyzer:
    """프랜차이즈 매출 분석 엔진"""

    def __init__(self):
        self.conn = get_connection()

    def close(self):
        self.conn.close()

    # ─── 1. 전체 현황 요약 ───
    def get_overview(self, days: int = 30) -> Dict:
        """전체 사업 현황 요약"""
        cutoff = (date.today() - timedelta(days=days)).isoformat()
        prev_cutoff = (date.today() - timedelta(days=days*2)).isoformat()
        today = date.today().isoformat()
        prev_end = cutoff

        cur = self.conn.cursor()

        # 현재 기간
        cur.execute("""
            SELECT
                COUNT(DISTINCT ds.store_id) as active_stores,
                SUM(ds.total_sales) as total_revenue,
                SUM(ds.total_orders) as total_orders,
                AVG(ds.total_sales) as avg_daily_sales,
                SUM(ds.net_sales) as net_revenue,
                SUM(ds.refund_amount) as total_refunds
            FROM daily_sales ds
            WHERE ds.sale_date >= ? AND ds.sale_date <= ?
        """, (cutoff, today))
        current = dict(cur.fetchone())

        # 이전 기간 (비교용)
        cur.execute("""
            SELECT
                SUM(total_sales) as total_revenue,
                SUM(total_orders) as total_orders,
                AVG(total_sales) as avg_daily_sales
            FROM daily_sales
            WHERE sale_date >= ? AND sale_date < ?
        """, (prev_cutoff, cutoff))
        previous = dict(cur.fetchone())

        # 성장률 계산
        def growth_rate(current_val, prev_val):
            if not prev_val or prev_val == 0:
                return 0
            return round(((current_val or 0) - prev_val) / prev_val * 100, 1)

        return {
            'period': f'최근 {days}일',
            'active_stores': current['active_stores'] or 0,
            'total_revenue': current['total_revenue'] or 0,
            'total_orders': current['total_orders'] or 0,
            'avg_daily_sales': round(current['avg_daily_sales'] or 0),
            'net_revenue': current['net_revenue'] or 0,
            'total_refunds': current['total_refunds'] or 0,
            'revenue_growth': growth_rate(current['total_revenue'],
                                          previous['total_revenue']),
            'orders_growth': growth_rate(current['total_orders'],
                                         previous['total_orders']),
        }

    # ─── 2. 브랜드별 분석 ───
    def get_brand_analysis(self, days: int = 30) -> List[Dict]:
        """브랜드별 매출 비교 분석"""
        cutoff = (date.today() - timedelta(days=days)).isoformat()
        cur = self.conn.cursor()
        cur.execute("""
            SELECT
                s.brand,
                COUNT(DISTINCT s.store_id) as store_count,
                SUM(ds.total_sales) as total_revenue,
                SUM(ds.total_orders) as total_orders,
                AVG(ds.total_sales) as avg_daily_sales,
                CASE WHEN SUM(ds.total_orders) > 0
                     THEN SUM(ds.total_sales) / SUM(ds.total_orders)
                     ELSE 0 END as avg_order_value
            FROM daily_sales ds
            JOIN stores s ON ds.store_id = s.store_id
            WHERE ds.sale_date >= ?
            GROUP BY s.brand
            ORDER BY total_revenue DESC
        """, (cutoff,))
        return [dict(r) for r in cur.fetchall()]

    # ─── 3. 매장별 랭킹 ───
    def get_store_ranking(self, days: int = 30, limit: int = 20) -> List[Dict]:
        """매장별 매출 랭킹"""
        cutoff = (date.today() - timedelta(days=days)).isoformat()
        cur = self.conn.cursor()
        cur.execute("""
            SELECT
                s.brand,
                s.store_name,
                SUM(ds.total_sales) as total_revenue,
                SUM(ds.total_orders) as total_orders,
                AVG(ds.total_sales) as avg_daily_sales,
                CASE WHEN SUM(ds.total_orders) > 0
                     THEN SUM(ds.total_sales) / SUM(ds.total_orders)
                     ELSE 0 END as avg_order_value,
                COUNT(DISTINCT ds.sale_date) as active_days
            FROM daily_sales ds
            JOIN stores s ON ds.store_id = s.store_id
            WHERE ds.sale_date >= ?
            GROUP BY s.store_id
            ORDER BY total_revenue DESC
            LIMIT ?
        """, (cutoff, limit))
        return [dict(r) for r in cur.fetchall()]

    # ─── 4. 일별 트렌드 ───
    def get_daily_trend(self, days: int = 30, brand: str = None) -> List[Dict]:
        """일별 매출 트렌드"""
        cutoff = (date.today() - timedelta(days=days)).isoformat()
        cur = self.conn.cursor()

        query = """
            SELECT
                ds.sale_date,
                SUM(ds.total_sales) as daily_revenue,
                SUM(ds.total_orders) as daily_orders,
                COUNT(DISTINCT ds.store_id) as active_stores
            FROM daily_sales ds
            JOIN stores s ON ds.store_id = s.store_id
            WHERE ds.sale_date >= ?
        """
        params = [cutoff]
        if brand:
            query += " AND s.brand = ?"
            params.append(brand)
        query += " GROUP BY ds.sale_date ORDER BY ds.sale_date"

        cur.execute(query, params)
        return [dict(r) for r in cur.fetchall()]

    # ─── 5. 요일별 패턴 ───
    def get_weekday_pattern(self, days: int = 90) -> List[Dict]:
        """요일별 매출 패턴 분석"""
        cutoff = (date.today() - timedelta(days=days)).isoformat()
        cur = self.conn.cursor()
        cur.execute("""
            SELECT
                CASE CAST(strftime('%w', sale_date) AS INTEGER)
                    WHEN 0 THEN '일요일'
                    WHEN 1 THEN '월요일'
                    WHEN 2 THEN '화요일'
                    WHEN 3 THEN '수요일'
                    WHEN 4 THEN '목요일'
                    WHEN 5 THEN '금요일'
                    WHEN 6 THEN '토요일'
                END as weekday,
                CAST(strftime('%w', sale_date) AS INTEGER) as day_num,
                AVG(total_sales) as avg_sales,
                AVG(total_orders) as avg_orders,
                COUNT(*) as data_points
            FROM daily_sales
            WHERE sale_date >= ?
            GROUP BY day_num
            ORDER BY day_num
        """, (cutoff,))
        return [dict(r) for r in cur.fetchall()]

    # ─── 6. 플랫폼별 분석 ───
    def get_platform_analysis(self, days: int = 30) -> List[Dict]:
        """플랫폼(채널)별 매출 분석"""
        cutoff = (date.today() - timedelta(days=days)).isoformat()
        cur = self.conn.cursor()
        cur.execute("""
            SELECT
                p.platform_name,
                p.platform_type,
                SUM(ds.total_sales) as total_revenue,
                SUM(ds.total_orders) as total_orders,
                COUNT(DISTINCT ds.store_id) as store_count,
                AVG(ds.total_sales) as avg_daily_sales
            FROM daily_sales ds
            JOIN platforms p ON ds.platform_id = p.platform_id
            WHERE ds.sale_date >= ?
            GROUP BY p.platform_id
            ORDER BY total_revenue DESC
        """, (cutoff,))
        return [dict(r) for r in cur.fetchall()]

    # ─── 7. 월별 추이 ───
    def get_monthly_trend(self, months: int = 12) -> List[Dict]:
        """월별 매출 추이"""
        cutoff = (date.today() - timedelta(days=months*30)).isoformat()
        cur = self.conn.cursor()
        cur.execute("""
            SELECT
                strftime('%Y-%m', sale_date) as month,
                SUM(total_sales) as monthly_revenue,
                SUM(total_orders) as monthly_orders,
                COUNT(DISTINCT store_id) as active_stores,
                AVG(total_sales) as avg_daily_sales
            FROM daily_sales
            WHERE sale_date >= ?
            GROUP BY month
            ORDER BY month
        """, (cutoff,))
        return [dict(r) for r in cur.fetchall()]

    # ─── 8. 인사이트 자동 도출 ───
    def generate_insights(self, days: int = 30) -> List[Dict]:
        """데이터 기반 자동 인사이트 생성"""
        insights = []

        # 매출 트렌드 인사이트
        overview = self.get_overview(days)
        if overview['revenue_growth'] > 10:
            insights.append({
                'type': 'positive',
                'category': '매출성장',
                'title': f"전기 대비 매출 {overview['revenue_growth']}% 성장",
                'description': f"지난 {days}일간 총 매출이 전 기간 대비 크게 성장했습니다.",
                'priority': 'high'
            })
        elif overview['revenue_growth'] < -10:
            insights.append({
                'type': 'negative',
                'category': '매출하락',
                'title': f"전기 대비 매출 {abs(overview['revenue_growth'])}% 하락",
                'description': f"매출 하락 원인 분석이 필요합니다.",
                'priority': 'critical'
            })

        # 요일별 패턴 인사이트
        weekday = self.get_weekday_pattern(days)
        if weekday:
            best_day = max(weekday, key=lambda x: x['avg_sales'])
            worst_day = min(weekday, key=lambda x: x['avg_sales'])
            insights.append({
                'type': 'info',
                'category': '영업패턴',
                'title': f"최고 매출 요일: {best_day['weekday']}",
                'description': (
                    f"{best_day['weekday']} 평균 매출이 가장 높고, "
                    f"{worst_day['weekday']}이 가장 낮습니다. "
                    f"요일별 프로모션 전략을 차별화하세요."
                ),
                'priority': 'medium'
            })

        # 매장 성과 편차 인사이트
        stores = self.get_store_ranking(days)
        if len(stores) >= 2:
            top_store = stores[0]
            bottom_store = stores[-1]
            if top_store['total_revenue'] and bottom_store['total_revenue']:
                gap = top_store['total_revenue'] / max(bottom_store['total_revenue'], 1)
                if gap > 3:
                    insights.append({
                        'type': 'warning',
                        'category': '매장편차',
                        'title': f"상·하위 매장 매출 격차 {gap:.1f}배",
                        'description': (
                            f"1위 {top_store['store_name']}과 "
                            f"하위 {bottom_store['store_name']} 간 "
                            f"매출 격차가 큽니다. 하위 매장 지원이 필요합니다."
                        ),
                        'priority': 'high'
                    })

        # 플랫폼 다각화 인사이트
        platforms = self.get_platform_analysis(days)
        delivery = [p for p in platforms if p['platform_type'] == 'delivery']
        if delivery:
            total_delivery = sum(p['total_revenue'] or 0 for p in delivery)
            total_all = sum(p['total_revenue'] or 0 for p in platforms)
            if total_all > 0:
                delivery_ratio = total_delivery / total_all * 100
                insights.append({
                    'type': 'info',
                    'category': '채널분석',
                    'title': f"배달 채널 매출 비중: {delivery_ratio:.1f}%",
                    'description': (
                        f"전체 매출 중 배달 플랫폼 비중이 {delivery_ratio:.1f}%입니다. "
                        f"{'배달 채널 확대를 고려하세요.' if delivery_ratio < 30 else '배달 의존도 관리가 필요합니다.'}"
                    ),
                    'priority': 'medium'
                })

        return insights

    # ─── 9. 크롤링 현황 ───
    def get_crawl_status(self, days: int = 7) -> List[Dict]:
        """최근 크롤링 실행 현황"""
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()
        cur = self.conn.cursor()
        cur.execute("""
            SELECT
                platform_name,
                store_name,
                status,
                message,
                records_count,
                completed_at,
                duration_seconds
            FROM crawl_logs
            WHERE completed_at >= ?
            ORDER BY completed_at DESC
            LIMIT 50
        """, (cutoff,))
        return [dict(r) for r in cur.fetchall()]


def generate_dashboard_data() -> Dict:
    """대시보드용 전체 데이터를 JSON으로 생성"""
    analyzer = FranchiseAnalyzer()

    data = {
        'generated_at': datetime.now().isoformat(),
        'overview': analyzer.get_overview(30),
        'brand_analysis': analyzer.get_brand_analysis(30),
        'store_ranking': analyzer.get_store_ranking(30, 20),
        'daily_trend': analyzer.get_daily_trend(30),
        'weekly_trend': analyzer.get_daily_trend(7),
        'weekday_pattern': analyzer.get_weekday_pattern(90),
        'platform_analysis': analyzer.get_platform_analysis(30),
        'monthly_trend': analyzer.get_monthly_trend(12),
        'insights': analyzer.generate_insights(30),
        'crawl_status': analyzer.get_crawl_status(7),
    }

    analyzer.close()

    # JSON 파일로 저장
    output_path = Path(__file__).parent.parent / "data" / "dashboard_data.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(str(output_path), 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2, default=str)

    print(f"📊 대시보드 데이터 생성 완료: {output_path}")
    return data


if __name__ == "__main__":
    data = generate_dashboard_data()
    print(f"\n전체 현황: {json.dumps(data['overview'], ensure_ascii=False, indent=2)}")
    print(f"\n인사이트 {len(data['insights'])}건:")
    for insight in data['insights']:
        icon = {'positive': '📈', 'negative': '📉', 'warning': '⚠️', 'info': 'ℹ️'}
        print(f"  {icon.get(insight['type'], '•')} {insight['title']}")
