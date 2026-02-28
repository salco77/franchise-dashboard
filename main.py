"""
프랜차이즈 매출 관리 시스템 - 메인 실행 모듈
전체 크롤링 파이프라인을 관리하고 실행합니다.
"""
import asyncio
import argparse
import json
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import List, Dict

# 프로젝트 루트를 path에 추가
sys.path.insert(0, str(Path(__file__).parent))

from config import load_config, save_config, SystemConfig, PlatformAccount
from database import init_database, get_connection

# 스크래퍼 임포트
from scrapers.smartro_scraper import SmartroScraper
from scrapers.toss_scraper import TossPlaceScraper
from scrapers.delivery_scraper import BaeminScraper, YogiyoScraper, CoupangEatsScraper
from scrapers.edi_scraper import (FirstPosScraper, UnionPosScraper,
                                   HyundaiEDIScraper, LotteScraper,
                                   NaverPayScraper, EasyPosScraper)


# 플랫폼명 → 스크래퍼 클래스 매핑
SCRAPER_MAP = {
    '스마트로': SmartroScraper,
    '토스플레이스': TossPlaceScraper,
    '파이서브(퍼스트포스)': FirstPosScraper,
    '파이서브': FirstPosScraper,
    '이지포스': EasyPosScraper,
    '유니온소프트': UnionPosScraper,
    '현대EDI': HyundaiEDIScraper,
    '롯데백화점': LotteScraper,
    '네이버페이': NaverPayScraper,
    '배달의민족': BaeminScraper,
    '요기요': YogiyoScraper,
    '쿠팡이츠': CoupangEatsScraper,
}


async def run_single_scraper(account: PlatformAccount, config: SystemConfig,
                              start_date: date, end_date: date) -> Dict:
    """단일 플랫폼 스크래퍼를 실행합니다."""
    scraper_class = SCRAPER_MAP.get(account.platform_name)
    if not scraper_class:
        print(f"⚠️ [{account.platform_name}] 지원되지 않는 플랫폼")
        return {'platform': account.platform_name, 'store': account.store_name,
                'status': 'skipped', 'message': '지원되지 않는 플랫폼'}

    scraper = scraper_class(
        account=account,
        headless=config.headless,
        request_delay=config.request_delay,
        screenshot_on_error=config.screenshot_on_error
    )
    return await scraper.run(start_date, end_date)


async def run_all_scrapers(config: SystemConfig, start_date: date = None,
                           end_date: date = None,
                           platform_filter: str = None,
                           brand_filter: str = None):
    """모든 (또는 필터링된) 스크래퍼를 실행합니다."""
    if start_date is None:
        start_date = date.today() - timedelta(days=30)
    if end_date is None:
        end_date = date.today()

    # 대상 계정 필터링
    accounts = config.accounts
    if platform_filter:
        accounts = [a for a in accounts if platform_filter in a.platform_name]
    if brand_filter:
        accounts = [a for a in accounts if brand_filter in a.brand]

    print(f"\n{'='*60}")
    print(f"🚀 프랜차이즈 매출 데이터 수집 시작")
    print(f"{'='*60}")
    print(f"  기간: {start_date} ~ {end_date}")
    print(f"  대상: {len(accounts)}개 계정")
    print(f"  동시 실행: {config.max_concurrent}개")
    print(f"{'='*60}\n")

    results = []
    # 동시성 제한을 위한 세마포어
    semaphore = asyncio.Semaphore(config.max_concurrent)

    async def limited_run(account):
        async with semaphore:
            return await run_single_scraper(account, config, start_date, end_date)

    # 모든 스크래퍼 병렬 실행
    tasks = [limited_run(acc) for acc in accounts]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # 결과 출력
    print(f"\n{'='*60}")
    print(f"📊 수집 결과 요약")
    print(f"{'='*60}")

    success_count = 0
    error_count = 0
    total_records = 0

    for r in results:
        if isinstance(r, Exception):
            print(f"  ❌ 예외 발생: {r}")
            error_count += 1
            continue

        status_icon = "✅" if r['status'] == 'success' else "❌" if r['status'] == 'error' else "⏭️"
        print(f"  {status_icon} [{r['platform']}] {r['store']}: {r['message']}")

        if r['status'] == 'success':
            success_count += 1
            total_records += r.get('records', 0)
        elif r['status'] == 'error':
            error_count += 1

    print(f"\n  성공: {success_count} | 실패: {error_count} | 총 수집: {total_records}건")
    print(f"{'='*60}\n")

    return results


def import_csv_data(csv_path: str, platform_name: str, brand: str,
                    store_name: str):
    """CSV 파일에서 매출 데이터를 직접 가져옵니다 (수동 임포트용)."""
    import pandas as pd
    from database import (get_or_create_store, get_or_create_platform,
                          insert_daily_sales)

    df = pd.read_csv(csv_path, encoding='utf-8-sig')
    conn = get_connection()
    store_id = get_or_create_store(brand, store_name, conn)
    platform_id = get_or_create_platform(platform_name, 'manual', '', conn)

    count = 0
    for _, row in df.iterrows():
        data = {
            'total_sales': int(row.get('매출액', row.get('total_sales', 0))),
            'total_orders': int(row.get('건수', row.get('total_orders', 0))),
            'card_sales': int(row.get('카드매출', row.get('card_sales', 0))),
            'cash_sales': int(row.get('현금매출', row.get('cash_sales', 0))),
            'delivery_sales': int(row.get('배달매출', row.get('delivery_sales', 0))),
        }
        sale_date = str(row.get('날짜', row.get('일자', row.get('date', ''))))
        if sale_date:
            insert_daily_sales(store_id, platform_id, sale_date, data, conn)
            count += 1

    conn.close()
    print(f"✅ {count}건 임포트 완료: {brand} {store_name} ({platform_name})")


def generate_sample_data():
    """테스트용 샘플 데이터를 생성합니다."""
    import random
    from database import (get_or_create_store, get_or_create_platform,
                          insert_daily_sales)

    brands_stores = {
        '시나본': ['양천구청점', '홈플러스아시아드점', '서면데시앙점', '속초동명점', '밀락더마켓'],
        '라떼킹': ['성수점', '명동점', '대화역점', '옥길점', '평택모곡점', '안암점', '학동점',
                  '천안백석이마트점']
    }
    platforms = {
        '스마트로': 'pos', '토스플레이스': 'pos', '배달의민족': 'delivery',
        '요기요': 'delivery', '쿠팡이츠': 'delivery', '현대EDI': 'edi',
        '롯데백화점': 'edi', '네이버페이': 'pos'
    }

    conn = get_connection()
    records = 0

    for brand, stores in brands_stores.items():
        for store in stores:
            store_id = get_or_create_store(brand, store, conn)

            # 각 매장별 2~3개 플랫폼 데이터 생성
            selected_platforms = random.sample(list(platforms.items()),
                                               min(3, len(platforms)))
            for plat_name, plat_type in selected_platforms:
                platform_id = get_or_create_platform(plat_name, plat_type, '', conn)

                # 최근 90일 데이터
                base_sales = random.randint(200000, 2000000)
                for i in range(90):
                    d = date.today() - timedelta(days=i)
                    # 주말 매출 증가, 평일 변동
                    day_factor = 1.3 if d.weekday() >= 5 else 1.0
                    daily_sales = int(base_sales * day_factor *
                                      random.uniform(0.7, 1.4))
                    orders = max(1, daily_sales // random.randint(8000, 25000))
                    card_ratio = random.uniform(0.6, 0.85)

                    data = {
                        'total_sales': daily_sales,
                        'total_orders': orders,
                        'card_sales': int(daily_sales * card_ratio),
                        'cash_sales': int(daily_sales * (1 - card_ratio)),
                        'delivery_sales': int(daily_sales * random.uniform(0, 0.4))
                                          if plat_type == 'delivery' else 0,
                        'avg_order_value': daily_sales // max(orders, 1),
                        'refund_amount': int(daily_sales * random.uniform(0, 0.03)),
                        'net_sales': int(daily_sales * random.uniform(0.92, 0.98)),
                    }
                    insert_daily_sales(store_id, platform_id,
                                       d.strftime('%Y-%m-%d'), data, conn)
                    records += 1

    conn.close()
    print(f"✅ 샘플 데이터 {records}건 생성 완료")


def main():
    parser = argparse.ArgumentParser(description='프랜차이즈 매출 관리 시스템')
    subparsers = parser.add_subparsers(dest='command', help='실행 명령')

    # init: DB 초기화
    sub_init = subparsers.add_parser('init', help='시스템 초기화')
    sub_init.add_argument('--sample', action='store_true', help='샘플 데이터 생성')

    # crawl: 크롤링 실행
    sub_crawl = subparsers.add_parser('crawl', help='매출 데이터 크롤링')
    sub_crawl.add_argument('--start', type=str, help='시작일 (YYYY-MM-DD)')
    sub_crawl.add_argument('--end', type=str, help='종료일 (YYYY-MM-DD)')
    sub_crawl.add_argument('--platform', type=str, help='특정 플랫폼만 실행')
    sub_crawl.add_argument('--brand', type=str, help='특정 브랜드만 실행')
    sub_crawl.add_argument('--visible', action='store_true', help='브라우저 표시')

    # import: CSV 데이터 임포트
    sub_import = subparsers.add_parser('import', help='CSV 데이터 임포트')
    sub_import.add_argument('--file', type=str, required=True, help='CSV 파일 경로')
    sub_import.add_argument('--platform', type=str, required=True, help='플랫폼명')
    sub_import.add_argument('--brand', type=str, required=True, help='브랜드명')
    sub_import.add_argument('--store', type=str, required=True, help='매장명')

    # config: 설정 변경
    sub_config = subparsers.add_parser('config', help='설정 관리')
    sub_config.add_argument('--schedule', type=str, choices=['manual', 'daily', 'weekly'])
    sub_config.add_argument('--time', type=str, help='스케줄 시간 (HH:MM)')
    sub_config.add_argument('--day', type=str, help='주간 실행 요일')
    sub_config.add_argument('--show', action='store_true', help='현재 설정 표시')

    # dashboard: 대시보드 실행
    sub_dash = subparsers.add_parser('dashboard', help='대시보드 생성/업데이트')

    args = parser.parse_args()

    if args.command == 'init':
        init_database()
        config = load_config()
        print(f"📋 {len(config.accounts)}개 플랫폼 계정 로드 완료")
        if args.sample:
            generate_sample_data()

    elif args.command == 'crawl':
        config = load_config()
        if args.visible:
            config.headless = False

        start = date.fromisoformat(args.start) if args.start else None
        end = date.fromisoformat(args.end) if args.end else None

        asyncio.run(run_all_scrapers(
            config, start, end,
            platform_filter=args.platform,
            brand_filter=args.brand
        ))

    elif args.command == 'import':
        init_database()
        import_csv_data(args.file, args.platform, args.brand, args.store)

    elif args.command == 'config':
        config = load_config()
        if args.show:
            print(json.dumps({
                'schedule_type': config.schedule_type,
                'schedule_time': config.schedule_time,
                'schedule_day': config.schedule_day,
                'accounts_count': len(config.accounts),
                'headless': config.headless,
                'max_concurrent': config.max_concurrent,
            }, ensure_ascii=False, indent=2))
        else:
            if args.schedule:
                config.schedule_type = args.schedule
            if args.time:
                config.schedule_time = args.time
            if args.day:
                config.schedule_day = args.day
            save_config(config)
            print("✅ 설정 저장 완료")

    elif args.command == 'dashboard':
        from analysis.analyzer import generate_dashboard_data
        generate_dashboard_data()
        print("✅ 대시보드 데이터 갱신 완료")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
