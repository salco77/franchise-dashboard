"""
스마트로(SmileBiz) POS 스크래퍼
URL: https://pos.smilebiz.co.kr/
경로: 비즈니스 파트너 > 판매현황 > 판매내역 > 가맹점 검색 > 전체조회
      또는 리포트 > 판매 > 판매내역 > 가맹점 검색 > 조회
"""
import asyncio
from datetime import date, timedelta
from typing import Dict, List
from .base_scraper import BaseScraper


class SmartroScraper(BaseScraper):
    PLATFORM_NAME = "스마트로"
    PLATFORM_TYPE = "pos"

    async def login(self) -> bool:
        """스마트로 POS 시스템 로그인"""
        try:
            await self.safe_navigate(self.account.url)
            await asyncio.sleep(2)

            # 로그인 폼 입력
            await self.safe_fill('input[name="userId"], input[type="text"]',
                                 self.account.login_id)
            await self.safe_fill('input[name="userPw"], input[type="password"]',
                                 self.account.password)

            # 회사코드가 있으면 입력
            if self.account.company_code:
                try:
                    await self.safe_fill('input[name="compCd"], input[name="companyCd"]',
                                         self.account.company_code, timeout=3000)
                except:
                    pass

            # 로그인 버튼 클릭
            await self.safe_click('button[type="submit"], .btn-login, #loginBtn')
            await asyncio.sleep(3)

            # 로그인 성공 확인 - URL 변경 또는 특정 요소 존재 확인
            current_url = self.page.url
            if 'login' not in current_url.lower() or 'main' in current_url.lower():
                return True

            # 팝업 닫기 시도
            try:
                await self.page.click('.popup-close, .modal-close, .btn-close',
                                      timeout=2000)
            except:
                pass

            return True
        except Exception as e:
            self.logger.error(f"스마트로 로그인 실패: {e}")
            return False

    async def fetch_sales_data(self, start_date: date, end_date: date) -> List[Dict]:
        """스마트로에서 판매내역 데이터를 수집"""
        results = []
        try:
            # 리포트 > 판매 > 판매내역 메뉴로 이동
            # 메뉴 구조에 따라 클릭 경로가 다를 수 있음
            menu_paths = [
                # 경로 1: 비즈니스 파트너 경로
                ['[data-menu="report"]', '[data-submenu="sales"]', '[data-submenu="salesDetail"]'],
                # 경로 2: 직접 URL
                [None],  # URL 직접 접근 시도
            ]

            # 판매내역 페이지로 이동 시도
            try:
                # 메뉴 클릭 시도
                await self.safe_click('a:has-text("리포트"), a:has-text("판매현황")',
                                      timeout=5000)
                await asyncio.sleep(1)
                await self.safe_click('a:has-text("판매"), a:has-text("판매내역")',
                                      timeout=5000)
                await asyncio.sleep(1)
                await self.safe_click('a:has-text("판매내역")', timeout=5000)
                await asyncio.sleep(2)
            except:
                self.logger.info("메뉴 네비게이션 실패, 대체 경로 시도")
                # URL로 직접 이동 시도
                try:
                    base_url = self.account.url.rstrip('/')
                    await self.safe_navigate(f"{base_url}/report/sales/detail")
                except:
                    pass

            # 날짜 범위 설정
            start_str = start_date.strftime('%Y-%m-%d')
            end_str = end_date.strftime('%Y-%m-%d')

            try:
                await self.safe_fill(
                    'input[name="startDate"], input.date-start, #startDate',
                    start_str, timeout=5000)
                await self.safe_fill(
                    'input[name="endDate"], input.date-end, #endDate',
                    end_str, timeout=5000)
            except:
                self.logger.warning("날짜 입력 필드를 찾을 수 없음")

            # 가맹점 검색 (메모에 있는 검색 경로 활용)
            if self.account.store_name:
                try:
                    await self.safe_fill(
                        'input[name="storeName"], input.search-store',
                        self.account.store_name, timeout=3000)
                except:
                    pass

            # 조회 버튼 클릭
            try:
                await self.safe_click(
                    'button:has-text("조회"), button:has-text("검색"), .btn-search',
                    timeout=5000)
                await asyncio.sleep(3)
            except:
                self.logger.warning("조회 버튼 클릭 실패")

            # 테이블 데이터 추출
            table_data = await self.extract_table_data()

            if table_data:
                for row in table_data:
                    record = self._parse_sales_row(row)
                    if record and record.get('date'):
                        results.append(record)

            self.logger.info(f"스마트로 데이터 {len(results)}건 수집")

        except Exception as e:
            self.logger.error(f"데이터 수집 에러: {e}")

        return results

    def _parse_sales_row(self, row: Dict) -> Dict:
        """테이블 행을 표준 매출 데이터 형식으로 변환"""
        # 스마트로 테이블 컬럼명에 맞춰 매핑
        date_val = row.get('날짜', row.get('거래일', row.get('일자', '')))
        return {
            'date': date_val,
            'total_sales': self.parse_korean_number(
                row.get('매출액', row.get('총매출', row.get('합계', '0')))),
            'total_orders': self.parse_korean_number(
                row.get('건수', row.get('거래건수', '0'))),
            'card_sales': self.parse_korean_number(
                row.get('카드', row.get('카드매출', '0'))),
            'cash_sales': self.parse_korean_number(
                row.get('현금', row.get('현금매출', '0'))),
            'net_sales': self.parse_korean_number(
                row.get('순매출', row.get('실매출', '0'))),
            'refund_amount': self.parse_korean_number(
                row.get('환불', row.get('취소', '0'))),
            'raw': row
        }
