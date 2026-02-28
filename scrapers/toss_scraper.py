"""
토스플레이스 스크래퍼
URL: https://merchant-report.tossplace.com/
매장별 매출 리포트 데이터 수집
"""
import asyncio
from datetime import date, timedelta
from typing import Dict, List
from .base_scraper import BaseScraper


class TossPlaceScraper(BaseScraper):
    PLATFORM_NAME = "토스플레이스"
    PLATFORM_TYPE = "pos"

    async def login(self) -> bool:
        """토스플레이스 로그인 (전화번호 + 비밀번호)"""
        try:
            await self.safe_navigate(self.account.url)
            await asyncio.sleep(2)

            # 전화번호 입력
            await self.safe_fill(
                'input[type="tel"], input[name="phone"], input[placeholder*="번호"]',
                self.account.login_id)

            # 비밀번호 입력
            await self.safe_fill(
                'input[type="password"]',
                self.account.password)

            # 로그인 버튼
            await self.safe_click(
                'button[type="submit"], button:has-text("로그인")')
            await asyncio.sleep(3)

            # SMS 인증이 필요할 수 있음 - 로그 남기기
            page_text = await self.page.text_content('body')
            if '인증' in page_text:
                self.logger.warning("SMS 인증 필요 - 수동 인증 후 세션 쿠키 저장 필요")
                # 쿠키 저장 기능으로 세션 유지 가능
                return False

            return True
        except Exception as e:
            self.logger.error(f"토스플레이스 로그인 실패: {e}")
            return False

    async def fetch_sales_data(self, start_date: date, end_date: date) -> List[Dict]:
        """토스플레이스 매출 리포트 데이터 수집"""
        results = []
        try:
            # 매출 리포트 페이지 이동
            await asyncio.sleep(2)

            # 날짜 범위 설정
            try:
                start_str = start_date.strftime('%Y-%m-%d')
                end_str = end_date.strftime('%Y-%m-%d')
                await self.safe_fill('#startDate, input[name="startDate"]',
                                     start_str, timeout=5000)
                await self.safe_fill('#endDate, input[name="endDate"]',
                                     end_str, timeout=5000)
            except:
                # 기간 선택 버튼 방식일 수 있음
                try:
                    await self.safe_click('button:has-text("1개월"), [data-period="month"]',
                                          timeout=3000)
                except:
                    pass

            # 조회
            try:
                await self.safe_click('button:has-text("조회"), button:has-text("확인")',
                                      timeout=5000)
            except:
                pass

            await asyncio.sleep(3)

            # 데이터 추출 (토스는 카드형 레이아웃일 수 있음)
            sales_data = await self.page.evaluate("""
                () => {
                    const results = [];
                    // 테이블 형식
                    const rows = document.querySelectorAll('table tbody tr, .report-row, .data-row');
                    rows.forEach(row => {
                        const cells = row.querySelectorAll('td, .cell, span');
                        if (cells.length >= 2) {
                            results.push({
                                date: cells[0]?.innerText?.trim() || '',
                                total_sales: cells[1]?.innerText?.trim() || '0',
                                total_orders: cells[2]?.innerText?.trim() || '0',
                                card_sales: cells[3]?.innerText?.trim() || '0',
                            });
                        }
                    });
                    // 카드형 레이아웃
                    if (results.length === 0) {
                        const cards = document.querySelectorAll('.card, .summary-card, [class*="card"]');
                        cards.forEach(card => {
                            const text = card.innerText;
                            results.push({ raw_text: text });
                        });
                    }
                    return results;
                }
            """)

            for row in sales_data:
                record = {
                    'date': row.get('date', ''),
                    'total_sales': self.parse_korean_number(row.get('total_sales', '0')),
                    'total_orders': self.parse_korean_number(row.get('total_orders', '0')),
                    'card_sales': self.parse_korean_number(row.get('card_sales', '0')),
                    'raw': row
                }
                if record['date']:
                    results.append(record)

        except Exception as e:
            self.logger.error(f"토스플레이스 데이터 수집 에러: {e}")

        return results
