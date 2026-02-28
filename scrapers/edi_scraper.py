"""
EDI/백화점/결제 플랫폼 스크래퍼
- 파이서브(퍼스트포스): https://asp.firstpos.co.kr
- 이지포스: EasyPOS (로컬 시스템)
- 유니온소프트: https://asp.unionpos.kr/
- 현대EDI: https://partners.ehyundai.com
- 롯데백화점: http://together.lotteshopping.com
- 네이버페이: https://admin.pay.naver.com
"""
import asyncio
from datetime import date
from typing import Dict, List
from .base_scraper import BaseScraper


class FirstPosScraper(BaseScraper):
    """파이서브(퍼스트포스) POS 스크래퍼"""
    PLATFORM_NAME = "파이서브"
    PLATFORM_TYPE = "pos"

    async def login(self) -> bool:
        try:
            await self.safe_navigate("https://asp.firstpos.co.kr")
            await asyncio.sleep(2)
            await self.safe_fill('input[name="userId"], input[type="text"]',
                                 self.account.login_id)
            await self.safe_fill('input[type="password"]',
                                 self.account.password)
            await self.safe_click('button[type="submit"], button:has-text("로그인"), .btn-login')
            await asyncio.sleep(3)
            return True
        except Exception as e:
            self.logger.error(f"파이서브 로그인 실패: {e}")
            return False

    async def fetch_sales_data(self, start_date: date, end_date: date) -> List[Dict]:
        results = []
        try:
            # 매출 조회 페이지 이동
            try:
                await self.safe_click('a:has-text("매출"), a:has-text("리포트")', timeout=5000)
                await asyncio.sleep(1)
                await self.safe_click('a:has-text("일별"), a:has-text("매출현황")', timeout=5000)
                await asyncio.sleep(2)
            except:
                pass

            # 날짜 설정 & 조회
            await self._set_date_range(start_date, end_date)
            table_data = await self.extract_table_data()
            results = self._parse_standard_table(table_data)
        except Exception as e:
            self.logger.error(f"파이서브 데이터 수집 에러: {e}")
        return results

    async def _set_date_range(self, start_date: date, end_date: date):
        try:
            await self.safe_fill('input[name="startDate"], #startDt',
                                 start_date.strftime('%Y-%m-%d'), timeout=5000)
            await self.safe_fill('input[name="endDate"], #endDt',
                                 end_date.strftime('%Y-%m-%d'), timeout=5000)
            await self.safe_click('button:has-text("조회"), .btn-search', timeout=5000)
            await asyncio.sleep(3)
        except:
            pass

    def _parse_standard_table(self, table_data: List[Dict]) -> List[Dict]:
        results = []
        for row in table_data:
            record = {
                'date': row.get('날짜', row.get('일자', '')),
                'total_sales': self.parse_korean_number(
                    row.get('매출', row.get('매출액', row.get('합계', '0')))),
                'total_orders': self.parse_korean_number(
                    row.get('건수', row.get('거래건수', '0'))),
                'card_sales': self.parse_korean_number(
                    row.get('카드', row.get('카드매출', '0'))),
                'cash_sales': self.parse_korean_number(
                    row.get('현금', row.get('현금매출', '0'))),
                'raw': row
            }
            if record['date']:
                results.append(record)
        return results


class UnionPosScraper(BaseScraper):
    """유니온소프트 POS 스크래퍼"""
    PLATFORM_NAME = "유니온소프트"
    PLATFORM_TYPE = "pos"

    async def login(self) -> bool:
        try:
            await self.safe_navigate("https://asp.unionpos.kr/")
            await asyncio.sleep(2)
            await self.safe_fill('input[name="userId"], input[type="text"]',
                                 self.account.login_id)
            await self.safe_fill('input[type="password"]',
                                 self.account.password)
            await self.safe_click('button[type="submit"], button:has-text("로그인")')
            await asyncio.sleep(3)
            return True
        except Exception as e:
            self.logger.error(f"유니온 로그인 실패: {e}")
            return False

    async def fetch_sales_data(self, start_date: date, end_date: date) -> List[Dict]:
        results = []
        try:
            try:
                await self.safe_click('a:has-text("매출"), a:has-text("보고서")', timeout=5000)
                await asyncio.sleep(2)
            except:
                pass

            table_data = await self.extract_table_data()
            for row in table_data:
                record = {
                    'date': row.get('날짜', row.get('일자', '')),
                    'total_sales': self.parse_korean_number(
                        row.get('매출', row.get('합계', '0'))),
                    'total_orders': self.parse_korean_number(
                        row.get('건수', '0')),
                    'raw': row
                }
                if record['date']:
                    results.append(record)
        except Exception as e:
            self.logger.error(f"유니온 데이터 수집 에러: {e}")
        return results


class HyundaiEDIScraper(BaseScraper):
    """현대백화점 EDI 스크래퍼"""
    PLATFORM_NAME = "현대EDI"
    PLATFORM_TYPE = "edi"

    async def login(self) -> bool:
        try:
            await self.safe_navigate("https://partners.ehyundai.com")
            await asyncio.sleep(2)
            await self.safe_fill('input[name="userId"], input[id="userId"]',
                                 self.account.login_id)
            await self.safe_fill('input[type="password"]',
                                 self.account.password)
            await self.safe_click('button[type="submit"], button:has-text("로그인"), a:has-text("로그인")')
            await asyncio.sleep(3)
            return True
        except Exception as e:
            self.logger.error(f"현대EDI 로그인 실패: {e}")
            return False

    async def fetch_sales_data(self, start_date: date, end_date: date) -> List[Dict]:
        results = []
        try:
            # 매출 조회 메뉴
            try:
                await self.safe_click('a:has-text("매출"), a:has-text("매입")', timeout=5000)
                await asyncio.sleep(2)
            except:
                pass

            table_data = await self.extract_table_data()
            for row in table_data:
                record = {
                    'date': row.get('일자', row.get('매출일', '')),
                    'total_sales': self.parse_korean_number(
                        row.get('매출액', row.get('매출', '0'))),
                    'total_orders': self.parse_korean_number(
                        row.get('건수', '0')),
                    'raw': row
                }
                if record['date']:
                    results.append(record)
        except Exception as e:
            self.logger.error(f"현대EDI 데이터 수집 에러: {e}")
        return results


class LotteScraper(BaseScraper):
    """롯데백화점 Together 스크래퍼"""
    PLATFORM_NAME = "롯데백화점"
    PLATFORM_TYPE = "edi"

    async def login(self) -> bool:
        try:
            await self.safe_navigate("http://together.lotteshopping.com")
            await asyncio.sleep(2)
            await self.safe_fill('input[name="userId"], input[id="userId"]',
                                 self.account.login_id)
            await self.safe_fill('input[type="password"]',
                                 self.account.password)

            # 회사코드 입력
            if self.account.company_code:
                try:
                    await self.safe_fill('input[name="compCd"], input[name="coCd"]',
                                         self.account.company_code, timeout=3000)
                except:
                    pass

            await self.safe_click('button[type="submit"], button:has-text("로그인"), input[type="submit"]')
            await asyncio.sleep(3)
            return True
        except Exception as e:
            self.logger.error(f"롯데 로그인 실패: {e}")
            return False

    async def fetch_sales_data(self, start_date: date, end_date: date) -> List[Dict]:
        results = []
        try:
            try:
                await self.safe_click('a:has-text("매출"), a:has-text("매입현황")', timeout=5000)
                await asyncio.sleep(2)
            except:
                pass

            table_data = await self.extract_table_data()
            for row in table_data:
                record = {
                    'date': row.get('일자', row.get('매출일', '')),
                    'total_sales': self.parse_korean_number(
                        row.get('매출금액', row.get('매출', '0'))),
                    'total_orders': self.parse_korean_number(
                        row.get('건수', '0')),
                    'raw': row
                }
                if record['date']:
                    results.append(record)
        except Exception as e:
            self.logger.error(f"롯데 데이터 수집 에러: {e}")
        return results


class NaverPayScraper(BaseScraper):
    """네이버페이 관리자 스크래퍼"""
    PLATFORM_NAME = "네이버페이"
    PLATFORM_TYPE = "pos"

    async def login(self) -> bool:
        try:
            await self.safe_navigate(
                "https://admin.pay.naver.com/e/v3/settlemgt/vatdeclaration")
            await asyncio.sleep(2)

            # 네이버 로그인은 네이버 계정으로 로그인
            await self.safe_fill('input[name="id"], input#id',
                                 self.account.login_id)
            await self.safe_fill('input[type="password"], input#pw',
                                 self.account.password)
            await self.safe_click('button[type="submit"], .btn_login, #log\\.login')
            await asyncio.sleep(3)

            # 캡차/2단계 인증 체크
            page_text = await self.page.text_content('body')
            if '보안' in page_text or 'captcha' in page_text.lower():
                self.logger.warning("네이버 보안 인증 필요 - 수동 인증 필요")
                return False

            return True
        except Exception as e:
            self.logger.error(f"네이버페이 로그인 실패: {e}")
            return False

    async def fetch_sales_data(self, start_date: date, end_date: date) -> List[Dict]:
        results = []
        try:
            # 정산 관리 페이지
            await asyncio.sleep(2)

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
                    'date': row.get('날짜', row.get('정산일', '')),
                    'total_sales': self.parse_korean_number(
                        row.get('결제금액', row.get('매출', '0'))),
                    'total_orders': self.parse_korean_number(
                        row.get('건수', '0')),
                    'net_sales': self.parse_korean_number(
                        row.get('정산금액', '0')),
                    'raw': row
                }
                if record['date']:
                    results.append(record)
        except Exception as e:
            self.logger.error(f"네이버페이 데이터 수집 에러: {e}")
        return results


class EasyPosScraper(BaseScraper):
    """이지포스 스크래퍼 (로컬 POS 시스템)"""
    PLATFORM_NAME = "이지포스"
    PLATFORM_TYPE = "pos"

    async def login(self) -> bool:
        try:
            # EasyPOS는 로컬 시스템일 수 있음
            self.logger.info("이지포스는 로컬 POS 시스템 - 웹 인터페이스 확인 필요")
            # 웹 관리 페이지가 있는 경우
            if self.account.url and self.account.url.startswith('http'):
                await self.safe_navigate(self.account.url)
                await asyncio.sleep(2)
                await self.safe_fill('input[type="text"]', self.account.login_id)
                await self.safe_fill('input[type="password"]', self.account.password)
                await self.safe_click('button[type="submit"], .btn-login')
                await asyncio.sleep(3)
                return True
            else:
                self.logger.warning("이지포스 웹 URL 없음 - 로컬 데이터 내보내기 필요")
                return False
        except Exception as e:
            self.logger.error(f"이지포스 로그인 실패: {e}")
            return False

    async def fetch_sales_data(self, start_date: date, end_date: date) -> List[Dict]:
        results = []
        self.logger.info("이지포스: 로컬 POS에서 매출 데이터를 CSV로 내보낸 후 import 기능 활용")
        return results
