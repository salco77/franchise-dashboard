"""
배달 플랫폼 통합 스크래퍼
- 배달의민족 (https://ceo.baemin.com/)
- 요기요 (https://ceo.yogiyo.co.kr/)
- 쿠팡이츠 (https://store.coupangeats.com/)
"""
import asyncio
from datetime import date, timedelta
from typing import Dict, List
from .base_scraper import BaseScraper


class BaeminScraper(BaseScraper):
    """배달의민족 사장님사이트 스크래퍼"""
    PLATFORM_NAME = "배달의민족"
    PLATFORM_TYPE = "delivery"

    async def login(self) -> bool:
        try:
            await self.safe_navigate("https://ceo.baemin.com/")
            await asyncio.sleep(2)

            # 아이디/비밀번호 로그인 탭 선택 (기본은 전화번호 로그인일 수 있음)
            try:
                await self.safe_click('button:has-text("아이디"), a:has-text("아이디")',
                                      timeout=3000)
                await asyncio.sleep(1)
            except:
                pass

            await self.safe_fill('input[name="userId"], input[type="text"]',
                                 self.account.login_id)
            await self.safe_fill('input[type="password"]',
                                 self.account.password)
            await self.safe_click('button[type="submit"], button:has-text("로그인")')
            await asyncio.sleep(3)

            # 매장 선택이 필요할 수 있음
            if self.account.company_code:
                try:
                    await self.safe_click(
                        f'button:has-text("{self.account.company_code}"), '
                        f'li:has-text("{self.account.company_code}")',
                        timeout=5000)
                    await asyncio.sleep(2)
                except:
                    self.logger.info("매장 선택 불필요 또는 이미 선택됨")

            return True
        except Exception as e:
            self.logger.error(f"배민 로그인 실패: {e}")
            return False

    async def fetch_sales_data(self, start_date: date, end_date: date) -> List[Dict]:
        results = []
        try:
            # 정산관리 > 매출내역 이동
            try:
                await self.safe_click('a:has-text("정산"), [href*="settlement"]',
                                      timeout=5000)
                await asyncio.sleep(1)
                await self.safe_click('a:has-text("매출"), a:has-text("정산내역")',
                                      timeout=5000)
                await asyncio.sleep(2)
            except:
                # 직접 URL 접근
                await self.safe_navigate("https://ceo.baemin.com/settlement/sales")

            # 기간 설정
            start_str = start_date.strftime('%Y-%m-%d')
            end_str = end_date.strftime('%Y-%m-%d')
            try:
                await self.safe_fill('input[name="startDate"], .date-picker-start',
                                     start_str, timeout=5000)
                await self.safe_fill('input[name="endDate"], .date-picker-end',
                                     end_str, timeout=5000)
                await self.safe_click('button:has-text("조회")', timeout=5000)
                await asyncio.sleep(3)
            except:
                pass

            # 테이블 데이터 추출
            table_data = await self.extract_table_data()
            for row in table_data:
                record = {
                    'date': row.get('일자', row.get('날짜', '')),
                    'total_sales': self.parse_korean_number(
                        row.get('주문금액', row.get('매출', '0'))),
                    'total_orders': self.parse_korean_number(
                        row.get('주문수', row.get('건수', '0'))),
                    'delivery_sales': self.parse_korean_number(
                        row.get('배달매출', row.get('배달', '0'))),
                    'net_sales': self.parse_korean_number(
                        row.get('정산금액', row.get('실입금', '0'))),
                    'raw': row
                }
                if record['date']:
                    results.append(record)

        except Exception as e:
            self.logger.error(f"배민 데이터 수집 에러: {e}")
        return results


class YogiyoScraper(BaseScraper):
    """요기요 사장님 사이트 스크래퍼"""
    PLATFORM_NAME = "요기요"
    PLATFORM_TYPE = "delivery"

    async def login(self) -> bool:
        try:
            await self.safe_navigate("https://ceo.yogiyo.co.kr/")
            await asyncio.sleep(2)

            await self.safe_fill('input[name="username"], input[type="text"]',
                                 self.account.login_id)
            await self.safe_fill('input[type="password"]',
                                 self.account.password)
            await self.safe_click('button[type="submit"], button:has-text("로그인")')
            await asyncio.sleep(3)
            return True
        except Exception as e:
            self.logger.error(f"요기요 로그인 실패: {e}")
            return False

    async def fetch_sales_data(self, start_date: date, end_date: date) -> List[Dict]:
        results = []
        try:
            # 매출관리 페이지 이동
            try:
                await self.safe_click('a:has-text("매출"), a:has-text("정산")',
                                      timeout=5000)
                await asyncio.sleep(2)
            except:
                await self.safe_navigate("https://ceo.yogiyo.co.kr/settlement")

            # 날짜 설정 및 조회
            start_str = start_date.strftime('%Y-%m-%d')
            end_str = end_date.strftime('%Y-%m-%d')
            try:
                await self.safe_fill('input[name="startDate"]', start_str, timeout=5000)
                await self.safe_fill('input[name="endDate"]', end_str, timeout=5000)
                await self.safe_click('button:has-text("조회")', timeout=5000)
                await asyncio.sleep(3)
            except:
                pass

            table_data = await self.extract_table_data()
            for row in table_data:
                record = {
                    'date': row.get('일자', row.get('날짜', '')),
                    'total_sales': self.parse_korean_number(
                        row.get('매출', row.get('주문금액', '0'))),
                    'total_orders': self.parse_korean_number(
                        row.get('건수', row.get('주문수', '0'))),
                    'delivery_sales': self.parse_korean_number(
                        row.get('매출', '0')),
                    'net_sales': self.parse_korean_number(
                        row.get('정산금액', '0')),
                    'raw': row
                }
                if record['date']:
                    results.append(record)
        except Exception as e:
            self.logger.error(f"요기요 데이터 수집 에러: {e}")
        return results


class CoupangEatsScraper(BaseScraper):
    """쿠팡이츠 사장님 사이트 스크래퍼"""
    PLATFORM_NAME = "쿠팡이츠"
    PLATFORM_TYPE = "delivery"

    async def login(self) -> bool:
        try:
            await self.safe_navigate(self.account.url or
                                     "https://store.coupangeats.com/merchant/login")
            await asyncio.sleep(2)

            await self.safe_fill('input[name="username"], input[type="text"], input[type="tel"]',
                                 self.account.login_id)
            await self.safe_fill('input[type="password"]',
                                 self.account.password)
            await self.safe_click('button[type="submit"], button:has-text("로그인")')
            await asyncio.sleep(3)
            return True
        except Exception as e:
            self.logger.error(f"쿠팡이츠 로그인 실패: {e}")
            return False

    async def fetch_sales_data(self, start_date: date, end_date: date) -> List[Dict]:
        results = []
        try:
            # 정산관리 페이지 이동
            try:
                await self.safe_navigate(
                    "https://store.coupangeats.com/merchant/management/settlement")
                await asyncio.sleep(3)
            except:
                await self.safe_click('a:has-text("정산"), a:has-text("매출")',
                                      timeout=5000)

            # 날짜 설정
            start_str = start_date.strftime('%Y-%m-%d')
            end_str = end_date.strftime('%Y-%m-%d')
            try:
                await self.safe_fill('input[name="startDate"]', start_str, timeout=5000)
                await self.safe_fill('input[name="endDate"]', end_str, timeout=5000)
                await self.safe_click('button:has-text("조회"), button:has-text("검색")',
                                      timeout=5000)
                await asyncio.sleep(3)
            except:
                pass

            table_data = await self.extract_table_data()
            for row in table_data:
                record = {
                    'date': row.get('일자', row.get('날짜', '')),
                    'total_sales': self.parse_korean_number(
                        row.get('매출', row.get('주문금액', '0'))),
                    'total_orders': self.parse_korean_number(
                        row.get('건수', row.get('주문수', '0'))),
                    'delivery_sales': self.parse_korean_number(
                        row.get('매출', '0')),
                    'net_sales': self.parse_korean_number(
                        row.get('정산금액', '0')),
                    'raw': row
                }
                if record['date']:
                    results.append(record)
        except Exception as e:
            self.logger.error(f"쿠팡이츠 데이터 수집 에러: {e}")
        return results
