"""
프랜차이즈 매출 관리 시스템 - 설정 및 계정 정보 파서
Excel 파일에서 플랫폼 계정 정보를 읽어 구조화합니다.
"""
import os
import json
import openpyxl
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional
from pathlib import Path

# 프로젝트 루트 경로
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
EXPORTS_DIR = BASE_DIR / "exports"

# DB 경로
DB_PATH = DATA_DIR / "franchise_sales.db"

# 기본 Excel 경로
DEFAULT_EXCEL_PATH = BASE_DIR.parent / "매출데이터계정정리.xlsx"


@dataclass
class PlatformAccount:
    """플랫폼 계정 정보"""
    platform_name: str          # 플랫폼 이름 (예: 스마트로)
    platform_type: str          # 유형: pos, edi, delivery
    url: str                    # 로그인 URL
    brand: str                  # 브랜드 (시나본/라떼킹)
    store_name: str             # 매장명
    login_id: str               # 로그인 ID
    password: str               # 비밀번호
    company_code: str = ""      # 회사코드 (있는 경우)
    memo: str = ""              # 메모/데이터 접근 경로


@dataclass
class SystemConfig:
    """시스템 전체 설정"""
    accounts: List[PlatformAccount] = field(default_factory=list)
    schedule_type: str = "manual"       # manual, daily, weekly
    schedule_time: str = "06:00"        # 스케줄 실행 시간
    schedule_day: str = "monday"        # weekly일 때 요일
    data_retention_days: int = 365      # 데이터 보존 기간
    max_concurrent: int = 3             # 동시 크롤링 수
    request_delay: float = 2.0          # 요청 간 대기 시간(초)
    headless: bool = True               # 브라우저 숨김 모드
    screenshot_on_error: bool = True    # 에러 시 스크린샷 저장
    proxy: Optional[str] = None         # 프록시 설정


def parse_excel_accounts(excel_path: str = None) -> List[PlatformAccount]:
    """Excel 파일에서 플랫폼 계정 정보를 파싱합니다."""
    if excel_path is None:
        excel_path = str(DEFAULT_EXCEL_PATH)

    wb = openpyxl.load_workbook(excel_path)
    ws = wb['EDI']

    accounts = []
    current_section = "pos"  # pos 또는 delivery
    current_platform = ""
    current_url = ""
    current_number = None

    for row in ws.iter_rows(min_row=2, values_only=True):
        # row: (_, number, platform, url, store, id, pw, company_code, memo)
        _, number, platform, url, store, login_id, pw, company_code, memo = row

        # 헤더 행 스킵 (첫 행이 컬럼명인 경우)
        if platform and str(platform).strip() in ('포스 및 EDI', '포스', 'EDI'):
            continue

        # 섹션 구분 ([배달] 등)
        if number and str(number).strip().startswith('['):
            section_text = str(number).strip().strip('[]')
            if '배달' in section_text:
                current_section = "delivery"
            continue

        # 새 플랫폼 시작
        if number and platform:
            current_number = number
            current_platform = str(platform).strip()
            if url and str(url).strip().startswith('http'):
                current_url = str(url).strip()

        # 계정 정보가 있는 행
        if login_id and pw:
            # store_name: 직접 매장명 또는 company_code에서 매장명 추출
            store_name = str(store).strip() if store else ""
            company_code_val = str(company_code).strip() if company_code else ""

            # 배달 플랫폼에서 company_code가 매장명인 경우
            if not store_name and company_code_val and current_section == "delivery":
                store_name = company_code_val
                company_code_val = ""

            brand = _detect_brand(store_name, current_platform, str(login_id))

            account = PlatformAccount(
                platform_name=current_platform,
                platform_type=current_section,
                url=current_url if current_url else "",
                brand=brand,
                store_name=store_name,
                login_id=str(login_id).strip(),
                password=str(pw).strip(),
                company_code=company_code_val,
                memo=str(memo).strip() if memo else ""
            )
            accounts.append(account)

    wb.close()
    return accounts


def _detect_brand(store_name: str, platform_name: str, login_id: str = "") -> str:
    """매장명, 플랫폼명, 로그인ID에서 브랜드를 감지합니다."""
    combined = f"{store_name} {platform_name} {login_id}".lower()

    if '시나본' in combined or 'cinnabon' in combined:
        return "시나본"
    elif '라떼킹' in combined or 'latte' in combined or 'latteking' in combined:
        return "라떼킹"
    else:
        return "기타"


def load_config(config_path: str = None) -> SystemConfig:
    """설정 파일을 로드합니다. 없으면 기본 설정을 생성합니다."""
    if config_path is None:
        config_path = str(BASE_DIR / "system_config.json")

    if os.path.exists(config_path):
        with open(config_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            config = SystemConfig(**{k: v for k, v in data.items() if k != 'accounts'})
            if 'accounts' in data:
                config.accounts = [PlatformAccount(**a) for a in data['accounts']]
            return config

    # 기본 설정 생성
    accounts = parse_excel_accounts()
    config = SystemConfig(accounts=accounts)
    save_config(config, config_path)
    return config


def save_config(config: SystemConfig, config_path: str = None):
    """설정을 파일로 저장합니다."""
    if config_path is None:
        config_path = str(BASE_DIR / "system_config.json")

    data = {
        'schedule_type': config.schedule_type,
        'schedule_time': config.schedule_time,
        'schedule_day': config.schedule_day,
        'data_retention_days': config.data_retention_days,
        'max_concurrent': config.max_concurrent,
        'request_delay': config.request_delay,
        'headless': config.headless,
        'screenshot_on_error': config.screenshot_on_error,
        'proxy': config.proxy,
        'accounts': [asdict(a) for a in config.accounts]
    }

    with open(config_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    accounts = parse_excel_accounts()
    print(f"총 {len(accounts)}개 계정 파싱 완료\n")
    for acc in accounts:
        print(f"[{acc.platform_type}] {acc.platform_name} | {acc.brand} {acc.store_name} | ID: {acc.login_id}")
