"""사이트 설정. 배포 전에 이 파일의 값만 바꾸면 됩니다."""
import os

# ── 사이트 기본 정보 ─────────────────────────────────────────────
SITE_NAME = "바이더딥 주식 인사이트"
SITE_TAGLINE = "초보 투자자를 위한 기업 펀더멘탈 · 주가 분석"
# 실제 도메인으로 바꾸세요 (sitemap, canonical, 공유 미리보기에 쓰입니다)
BASE_URL = (os.environ.get("SITE_BASE_URL") or "https://example.com").rstrip("/")
# 사이트가 하위 경로에 있을 때(예: https://아이디.github.io/stock-insight) 링크 앞에 붙는 경로
ROOT_PATH = "/" + BASE_URL.split("://", 1)[-1].partition("/")[2] if "/" in BASE_URL.split("://", 1)[-1] else ""
ROOT_PATH = ROOT_PATH.rstrip("/")

# 네이버 블로그 주소 (사이트 곳곳에 블로그 링크가 들어갑니다)
BLOG_NAME = "계획있는 바이더딥"
BLOG_URL = os.environ.get("BLOG_URL", "https://blog.naver.com/")

# ── 광고 (Google AdSense) ────────────────────────────────────────
# 승인 후 "ca-pub-XXXXXXXXXXXXXXXX" 형식의 게시자 ID를 넣으세요. 비어 있으면 광고 코드가 들어가지 않습니다.
ADSENSE_CLIENT = os.environ.get("ADSENSE_CLIENT", "")
# 수동 광고 단위 슬롯 ID (선택). 비어 있으면 자동 광고만 사용합니다.
ADSENSE_SLOT_TOP = os.environ.get("ADSENSE_SLOT_TOP", "")
ADSENSE_SLOT_MID = os.environ.get("ADSENSE_SLOT_MID", "")

# 네이버 서치어드바이저 / 구글 서치콘솔 소유 확인 메타태그 값 (선택)
NAVER_SITE_VERIFICATION = os.environ.get("NAVER_SITE_VERIFICATION", "")
GOOGLE_SITE_VERIFICATION = os.environ.get("GOOGLE_SITE_VERIFICATION", "")

# ── 데이터 범위 ─────────────────────────────────────────────────
# "ALL" = 상장사 전체 (우선주·스팩·리츠 제외). 쉼표로 종목코드를 주면 그 종목만.
UNIVERSE = os.environ.get("UNIVERSE", "ALL")
YEARS_BACK = 6          # 재무제표를 몇 년 치 가져올지 (TTM 계산 때문에 1년 여유)
PRICE_DAYS = 1300       # 주가 일봉 개수 (약 5년)

# ── API 키 (GitHub Secrets 로 넣습니다. 코드에 직접 쓰지 마세요) ───────
DART_API_KEY = os.environ.get("DART_API_KEY", "")

DATA_DIR = os.environ.get("DATA_DIR", os.path.join(os.path.dirname(__file__), "data"))
DIST_DIR = os.environ.get("DIST_DIR", os.path.join(os.path.dirname(__file__), "dist"))
BLOG_DIR = os.environ.get("BLOG_DIR", os.path.join(os.path.dirname(__file__), "blog_drafts"))
