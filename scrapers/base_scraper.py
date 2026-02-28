"""
기본 스크래퍼 클래스 - 모든 플랫폼 스크래퍼의 부모 클래스
Playwright 기반 브라우저 자동화 + 안티 디텍션 기법 적용
"""
import asyncio
import json
import logging
import os
import time
from abc import ABC, abstractmethod
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Tuple
from pathlib import Path

try:
    from playwright.async_api import async_playwright, Page, Browser, BrowserContext
except ImportError:
    print("⚠️ playwright 미설치. 설치: pip install playwright && playwright install chromium")

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from config import PlatformAccount, LOGS_DIR
from database import (get_connection, get_or_create_store, get_or_create_platform,
                      insert_daily_sales, log_crawl)


class BaseScraper(ABC):
    """
    모든 플랫폼 스크래퍼의 기본 클래스.
    공통 기능: 브라우저 제어, 로그인, 에러 핸들링, 데이터 저장
    """

    PLATFORM_NAME = "base"
    PLATFORM_TYPE = "pos"  # pos, edi, delivery

    def __init__(self, account: PlatformAccount, headless: bool = True,
                 request_delay: float = 2.0, screenshot_on_error: bool = True):
        self.account = account
        self.headless = headless
        self.request_delay = request_delay
        self.screenshot_on_error = screenshot_on_error
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.logger = self._setup_logger()
        self._start_time = None

    def _setup_logger(self) -> logging.Logger:
        """로거를 설정합니다."""
        os.makedirs(LOGS_DIR, exist_ok=True)
        logger = logging.getLogger(
            f"{self.PLATFORM_NAME}_{self.account.store_name}")
        logger.setLevel(logging.INFO)

        if not logger.handlers:
            # 파일 핸들러
            log_file = LOGS_DIR / f"{self.PLATFORM_NAME}_{datetime.now():%Y%m%d}.log"
            fh = logging.FileHandler(str(log_file), encoding='utf-8')
            fh.setLevel(logging.DEBUG)

            # 콘솔 핸들러
            ch = logging.StreamHandler()
            ch.setLevel(logging.INFO)

            formatter = logging.Formatter(
                '%(asctime)s [%(name)s] %(levelname)s: %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            fh.setFormatter(formatter)
            ch.setFormatter(formatter)
            logger.addHandler(fh)
            logger.addHandler(ch)

        return logger

    async def init_browser(self):
        """Playwright 브라우저를 초기화합니다."""
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(
            headless=self.headless,
            args=[
                '--no-first-run',
                '--disable-blink-features=AutomationControlled',
                '--disable-dev-shm-usage',
                '--no-sandbox',
            ]
        )
        self.context = await self.browser.new_context(
            viewport={'width': 1920, 'height': 1080},
            user_agent=(
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                'AppleWebKit/537.36 (KHTML, like Gecko) '
                'Chrome/121.0.0.0 Safari/537.36'
            ),
            locale='ko-KR',
            timezone_id='Asia/Seoul',
        )
        # 안티봇 탐지 우회
        await self.context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3] });
            window.chrome = { runtime: {} };
        """)
        self.page = await self.context.new_page()
        self.logger.info("브라우저 초기화 완료")

    async def close_browser(self):
        """브라우저를 종료합니다."""
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
        self.logger.info("브라우저 종료")

    async def safe_navigate(self, url: str, wait_until: str = "networkidle",
                            timeout: int = 30000):
        """안전하게 페이지를 이동합니다."""
        try:
            await self.page.goto(url, wait_until=wait_until, timeout=timeout)
            await asyncio.sleep(self.request_delay)
        except Exception as e:
            self.logger.warning(f"페이지 이동 실패: {url} - {e}")
            # domcontentloaded로 재시도
            try:
                await self.page.goto(url, wait_until="domcontentloaded",
                                     timeout=timeout)
                await asyncio.sleep(self.request_delay)
            except Exception as e2:
                self.logger.error(f"페이지 이동 재시도 실패: {e2}")
                raise

    async def safe_click(self, selector: str, timeout: int = 10000):
        """안전하게 요소를 클릭합니다."""
        try:
            await self.page.wait_for_selector(selector, timeout=timeout)
            await self.page.click(selector)
            await asyncio.sleep(0.5)
        except Exception as e:
            self.logger.warning(f"클릭 실패 ({selector}): {e}")
            raise

    async def safe_fill(self, selector: str, value: str, timeout: int = 10000):
        """안전하게 입력 필드를 채웁니다."""
        try:
            await self.page.wait_for_selector(selector, timeout=timeout)
            await self.page.fill(selector, value)
            await asyncio.sleep(0.3)
        except Exception as e:
            self.logger.warning(f"입력 실패 ({selector}): {e}")
            raise

    async def take_screenshot(self, name: str = "screenshot"):
        """스크린샷을 저장합니다."""
        os.makedirs(LOGS_DIR / "screenshots", exist_ok=True)
        filename = LOGS_DIR / "screenshots" / f"{name}_{datetime.now():%Y%m%d_%H%M%S}.png"
        await self.page.screenshot(path=str(filename), full_page=True)
        self.logger.info(f"스크린샷 저장: {filename}")

    async def wait_for_table_data(self, table_selector: str,
                                   timeout: int = 15000) -> str:
        """테이블 데이터가 로드될 때까지 기다린 후 HTML을 반환합니다."""
        await self.page.wait_for_selector(table_selector, timeout=timeout)
        await asyncio.sleep(1)
        return await self.page.inner_html(table_selector)

    async def extract_table_data(self, table_selector: str = "table") -> List[Dict]:
        """HTML 테이블을 파싱하여 딕셔너리 리스트로 변환합니다."""
        data = await self.page.evaluate(f"""
            () => {{
                const table = document.querySelector('{table_selector}');
                if (!table) return [];

                const headers = [];
                const headerCells = table.querySelectorAll('thead th, tr:first-child th, tr:first-child td');
                headerCells.forEach(cell => headers.push(cell.innerText.trim()));

                const rows = [];
                const bodyRows = table.querySelectorAll('tbody tr, tr:not(:first-child)');
                bodyRows.forEach(row => {{
                    const cells = row.querySelectorAll('td');
                    if (cells.length === 0) return;
                    const rowData = {{}};
                    cells.forEach((cell, i) => {{
                        const key = headers[i] || `col_${{i}}`;
                        rowData[key] = cell.innerText.trim();
                    }});
                    rows.push(rowData);
                }});
                return rows;
            }}
        """)
        return data

    def parse_korean_number(self, text: str) -> int:
        """한국어 숫자 형식을 정수로 변환합니다. (예: '1,234,567원' → 1234567)"""
        if not text:
            return 0
        cleaned = text.replace(',', '').replace('원', '').replace('₩', '')
        cleaned = cleaned.replace(' ', '').replace('-', '0')
        try:
            return int(float(cleaned))
        except (ValueError, TypeError):
            return 0

    @abstractmethod
    async def login(self) -> bool:
        """플랫폼에 로그인합니다. 성공 시 True 반환."""
        pass

    @abstractmethod
    async def fetch_sales_data(self, start_date: date, end_date: date) -> List[Dict]:
        """매출 데이터를 가져옵니다."""
        pass

    async def run(self, start_date: date = None, end_date: date = None) -> Dict:
        """전체 크롤링 프로세스를 실행합니다."""
        if start_date is None:
            start_date = date.today() - timedelta(days=30)
        if end_date is None:
            end_date = date.today()

        self._start_time = time.time()
        result = {
            'platform': self.PLATFORM_NAME,
            'store': self.account.store_name,
            'status': 'error',
            'records': 0,
            'message': ''
        }

        try:
            self.logger.info(
                f"=== {self.PLATFORM_NAME} / {self.account.store_name} 크롤링 시작 ===")
            self.logger.info(f"기간: {start_date} ~ {end_date}")

            await self.init_browser()

            # 로그인
            login_ok = await self.login()
            if not login_ok:
                result['message'] = "로그인 실패"
                self.logger.error("로그인 실패")
                if self.screenshot_on_error:
                    await self.take_screenshot(f"login_fail_{self.PLATFORM_NAME}")
                return result

            self.logger.info("로그인 성공")

            # 데이터 수집
            sales_data = await self.fetch_sales_data(start_date, end_date)
            self.logger.info(f"수집된 데이터: {len(sales_data)}건")

            # DB 저장
            conn = get_connection()
            store_id = get_or_create_store(
                self.account.brand, self.account.store_name, conn)
            platform_id = get_or_create_platform(
                self.PLATFORM_NAME, self.PLATFORM_TYPE, self.account.url, conn)

            for record in sales_data:
                insert_daily_sales(store_id, platform_id,
                                   record.get('date', ''), record, conn)

            conn.close()

            duration = time.time() - self._start_time
            result['status'] = 'success'
            result['records'] = len(sales_data)
            result['message'] = f"{len(sales_data)}건 수집 완료 ({duration:.1f}초)"

            log_crawl(
                self.PLATFORM_NAME, self.account.store_name,
                'success', result['message'], len(sales_data),
                datetime.now().isoformat(), duration
            )

        except Exception as e:
            duration = time.time() - (self._start_time or time.time())
            result['message'] = str(e)
            self.logger.error(f"크롤링 에러: {e}", exc_info=True)

            if self.screenshot_on_error and self.page:
                try:
                    await self.take_screenshot(f"error_{self.PLATFORM_NAME}")
                except:
                    pass

            log_crawl(
                self.PLATFORM_NAME, self.account.store_name,
                'error', str(e), 0,
                datetime.now().isoformat(), duration
            )

        finally:
            await self.close_browser()

        return result
