"""
프랜차이즈 매출 관리 시스템 - 데이터베이스 모듈
SQLite 기반으로 매출 데이터를 통합 관리합니다.
"""
import sqlite3
import os
from datetime import datetime, date
from typing import List, Dict, Optional, Tuple
from config import DB_PATH, DATA_DIR


def get_connection() -> sqlite3.Connection:
    """DB 연결을 반환합니다."""
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_database():
    """데이터베이스 테이블을 초기화합니다."""
    conn = get_connection()
    cursor = conn.cursor()

    # 매장 마스터 테이블
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS stores (
            store_id INTEGER PRIMARY KEY AUTOINCREMENT,
            brand TEXT NOT NULL,              -- 시나본, 라떼킹
            store_name TEXT NOT NULL,         -- 매장명
            region TEXT DEFAULT '',           -- 지역
            store_type TEXT DEFAULT '',       -- 직영/가맹
            open_date TEXT,                   -- 개점일
            status TEXT DEFAULT 'active',     -- active/closed
            created_at TEXT DEFAULT (datetime('now','localtime')),
            UNIQUE(brand, store_name)
        )
    """)

    # 플랫폼 마스터 테이블
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS platforms (
            platform_id INTEGER PRIMARY KEY AUTOINCREMENT,
            platform_name TEXT NOT NULL UNIQUE,
            platform_type TEXT NOT NULL,      -- pos, edi, delivery
            url TEXT DEFAULT '',
            created_at TEXT DEFAULT (datetime('now','localtime'))
        )
    """)

    # 일별 매출 데이터 (핵심 테이블)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS daily_sales (
            sale_id INTEGER PRIMARY KEY AUTOINCREMENT,
            store_id INTEGER NOT NULL,
            platform_id INTEGER NOT NULL,
            sale_date TEXT NOT NULL,           -- YYYY-MM-DD
            total_sales INTEGER DEFAULT 0,    -- 총 매출액 (원)
            total_orders INTEGER DEFAULT 0,   -- 총 주문 수
            card_sales INTEGER DEFAULT 0,     -- 카드 매출
            cash_sales INTEGER DEFAULT 0,     -- 현금 매출
            delivery_sales INTEGER DEFAULT 0, -- 배달 매출
            avg_order_value INTEGER DEFAULT 0, -- 평균 주문 단가
            refund_amount INTEGER DEFAULT 0,  -- 환불액
            net_sales INTEGER DEFAULT 0,      -- 순매출
            collected_at TEXT DEFAULT (datetime('now','localtime')),
            raw_data TEXT DEFAULT '',          -- 원본 JSON 데이터
            FOREIGN KEY (store_id) REFERENCES stores(store_id),
            FOREIGN KEY (platform_id) REFERENCES platforms(platform_id),
            UNIQUE(store_id, platform_id, sale_date)
        )
    """)

    # 시간대별 매출 (선택적)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS hourly_sales (
            hourly_id INTEGER PRIMARY KEY AUTOINCREMENT,
            store_id INTEGER NOT NULL,
            platform_id INTEGER NOT NULL,
            sale_date TEXT NOT NULL,
            hour INTEGER NOT NULL,            -- 0~23
            sales_amount INTEGER DEFAULT 0,
            order_count INTEGER DEFAULT 0,
            FOREIGN KEY (store_id) REFERENCES stores(store_id),
            FOREIGN KEY (platform_id) REFERENCES platforms(platform_id),
            UNIQUE(store_id, platform_id, sale_date, hour)
        )
    """)

    # 메뉴별 매출
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS menu_sales (
            menu_id INTEGER PRIMARY KEY AUTOINCREMENT,
            store_id INTEGER NOT NULL,
            platform_id INTEGER NOT NULL,
            sale_date TEXT NOT NULL,
            menu_name TEXT NOT NULL,
            category TEXT DEFAULT '',
            quantity INTEGER DEFAULT 0,
            unit_price INTEGER DEFAULT 0,
            total_amount INTEGER DEFAULT 0,
            FOREIGN KEY (store_id) REFERENCES stores(store_id),
            FOREIGN KEY (platform_id) REFERENCES platforms(platform_id)
        )
    """)

    # 크롤링 로그
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS crawl_logs (
            log_id INTEGER PRIMARY KEY AUTOINCREMENT,
            platform_name TEXT NOT NULL,
            store_name TEXT NOT NULL,
            status TEXT NOT NULL,             -- success, error, skipped
            message TEXT DEFAULT '',
            records_count INTEGER DEFAULT 0,
            started_at TEXT,
            completed_at TEXT,
            duration_seconds REAL DEFAULT 0
        )
    """)

    # 인덱스 생성
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_daily_sales_date ON daily_sales(sale_date)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_daily_sales_store ON daily_sales(store_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_daily_sales_platform ON daily_sales(platform_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_hourly_sales_date ON hourly_sales(sale_date)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_menu_sales_date ON menu_sales(sale_date)")

    conn.commit()
    conn.close()
    print("✅ 데이터베이스 초기화 완료")


def get_or_create_store(brand: str, store_name: str, conn: sqlite3.Connection = None) -> int:
    """매장 ID를 조회하거나 새로 생성합니다."""
    close_conn = False
    if conn is None:
        conn = get_connection()
        close_conn = True

    cursor = conn.cursor()
    cursor.execute("SELECT store_id FROM stores WHERE brand=? AND store_name=?",
                   (brand, store_name))
    row = cursor.fetchone()
    if row:
        store_id = row['store_id']
    else:
        cursor.execute("INSERT INTO stores (brand, store_name) VALUES (?, ?)",
                       (brand, store_name))
        store_id = cursor.lastrowid
        conn.commit()

    if close_conn:
        conn.close()
    return store_id


def get_or_create_platform(platform_name: str, platform_type: str,
                           url: str = "", conn: sqlite3.Connection = None) -> int:
    """플랫폼 ID를 조회하거나 새로 생성합니다."""
    close_conn = False
    if conn is None:
        conn = get_connection()
        close_conn = True

    cursor = conn.cursor()
    cursor.execute("SELECT platform_id FROM platforms WHERE platform_name=?",
                   (platform_name,))
    row = cursor.fetchone()
    if row:
        platform_id = row['platform_id']
    else:
        cursor.execute(
            "INSERT INTO platforms (platform_name, platform_type, url) VALUES (?, ?, ?)",
            (platform_name, platform_type, url))
        platform_id = cursor.lastrowid
        conn.commit()

    if close_conn:
        conn.close()
    return platform_id


def insert_daily_sales(store_id: int, platform_id: int, sale_date: str,
                       data: Dict, conn: sqlite3.Connection = None):
    """일별 매출 데이터를 저장합니다 (UPSERT)."""
    import json as _json
    close_conn = False
    if conn is None:
        conn = get_connection()
        close_conn = True

    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO daily_sales
            (store_id, platform_id, sale_date, total_sales, total_orders,
             card_sales, cash_sales, delivery_sales, avg_order_value,
             refund_amount, net_sales, raw_data)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(store_id, platform_id, sale_date)
        DO UPDATE SET
            total_sales = excluded.total_sales,
            total_orders = excluded.total_orders,
            card_sales = excluded.card_sales,
            cash_sales = excluded.cash_sales,
            delivery_sales = excluded.delivery_sales,
            avg_order_value = excluded.avg_order_value,
            refund_amount = excluded.refund_amount,
            net_sales = excluded.net_sales,
            raw_data = excluded.raw_data,
            collected_at = datetime('now','localtime')
    """, (
        store_id, platform_id, sale_date,
        data.get('total_sales', 0),
        data.get('total_orders', 0),
        data.get('card_sales', 0),
        data.get('cash_sales', 0),
        data.get('delivery_sales', 0),
        data.get('avg_order_value', 0),
        data.get('refund_amount', 0),
        data.get('net_sales', 0),
        _json.dumps(data.get('raw', {}), ensure_ascii=False)
    ))
    conn.commit()

    if close_conn:
        conn.close()


def log_crawl(platform_name: str, store_name: str, status: str,
              message: str = "", records_count: int = 0,
              started_at: str = "", duration: float = 0):
    """크롤링 로그를 기록합니다."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO crawl_logs
            (platform_name, store_name, status, message, records_count,
             started_at, completed_at, duration_seconds)
        VALUES (?, ?, ?, ?, ?, ?, datetime('now','localtime'), ?)
    """, (platform_name, store_name, status, message, records_count,
          started_at, duration))
    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_database()
    print(f"DB 위치: {DB_PATH}")
