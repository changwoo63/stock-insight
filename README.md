# 바이더딥 주식 인사이트

초보 투자자를 위한 기업 펀더멘탈 · 주가 분석 사이트. 네이버 블로그 **계획있는 바이더딥**과 연결해 운영합니다.

- **종목 페이지** (상장사 전체, 약 2,000개): 주가 · PER/PBR/ROE · 4가지 체크(성장성/수익성/안정성/밸류에이션) · 쉬운 말 해설 · **PER 밴드** · **실적↔주가 상관관계** (지수 비교 그래프 + 산점도) · 연간/분기 실적
- **실적↔주가 분석 페이지**: 상장사 전체를 이익 증가율·PER·ROE로 5개 그룹으로 나눠 이후 1년 주가를 비교 (매주 갱신 → 블로그 주간 글 소재)
- **초보자 용어사전**, 사이트 소개, 개인정보처리방침(애드센스 심사에 필요)
- SEO: 종목별 제목/설명, canonical, sitemap.xml, robots.txt, 공유 미리보기 이미지, 네이버·구글 소유 확인 태그
- 광고: 애드센스 ID만 넣으면 자동 광고 + ads.txt 생성, 슬롯 ID를 넣으면 페이지 중간 광고 단위
- **네이버 블로그 초안 자동 생성**: 매일 `blog_drafts/` 에 주간 글 1개 + 시총 상위 30개 종목 글 (utm 링크 포함)

## 구조

```
config.py               사이트 이름·도메인·광고 ID 등 설정
pipeline/fetch.py       DART 재무제표 + 주가 수집 → data/companies/*.json
pipeline/analyze.py     지표 계산, PER 밴드, 상관관계, 해설 문장
pipeline/build.py       정적 사이트(dist/) 생성
pipeline/blog.py        네이버 블로그 글 초안
templates/, static/     화면 (외부 라이브러리 없는 SVG 차트)
.github/workflows/daily.yml  평일 18:17 자동 수집·빌드·배포
```

## 데이터 출처

| 데이터 | 출처 | 비고 |
|---|---|---|
| 재무제표 (매출·영업이익·순이익·자산·부채·자본), 주식 수, 시장 구분 | 금융감독원 OpenDART API | 공공 데이터, 무료 인증키 |
| 일별 주가 | 네이버 차트 데이터 (fchart.stock.naver.com) | 비공식 엔드포인트 (아래 '주의' 참고) |

## 시작하기 (처음 한 번)

1. **OpenDART 인증키**: https://opendart.fss.or.kr → 인증키 신청 (무료, 즉시 발급)
2. **GitHub 저장소** 만들고 이 코드를 올리기
3. 저장소 **Settings → Secrets and variables → Actions**
   - Secrets: `DART_API_KEY`
   - Variables: `SITE_BASE_URL` (예: `https://bythedip.kr`), `BLOG_URL` (블로그 주소), 도메인을 연결하면 `CUSTOM_DOMAIN` (예: `bythedip.kr`)
4. **Settings → Pages → Source: GitHub Actions**
5. **Actions → daily-build → Run workflow** (첫 실행은 전 종목 수집이라 30~60분 걸려요. 다음부터는 캐시 덕분에 빨라요)

로컬 실행:
```bash
pip install -r requirements.txt
DART_API_KEY=발급키 python -m pipeline.fetch --limit 30
python -m pipeline.build && cd dist && python -m http.server
```

## 광고 수익화 순서

1. **도메인 구입** (연 1~2만 원). 애드센스는 `*.github.io` 같은 남의 하위 도메인을 사실상 승인하지 않아요. 도메인 DNS를 GitHub Pages로 연결.
2. **구글 서치콘솔 + 네이버 서치어드바이저**에 사이트 등록, `sitemap.xml` 제출 (확인 코드는 `GOOGLE_SITE_VERIFICATION`, `NAVER_SITE_VERIFICATION` 변수로)
3. 방문자가 조금 생기면 **애드센스 신청** → 승인 후 `ADSENSE_CLIENT` 변수에 `ca-pub-…` 입력 → 다음 빌드부터 광고·ads.txt 자동 반영
4. 원하면 애드센스에서 디스플레이 광고 단위를 2개 만들고 `ADSENSE_SLOT_TOP`, `ADSENSE_SLOT_MID` 입력

## 네이버 블로그 연동

- 네이버 블로그는 외부 스크립트·위젯을 막아서 사이트를 블로그 안에 넣을 수 없어요. 대신 **블로그 글 → 사이트 링크** 방식입니다.
- Actions 실행 결과의 **blog-drafts** 아티팩트를 받으면 글 초안(.txt)이 있어요. 링크에 `utm_source=naver_blog` 가 붙어 있어 유입을 측정할 수 있습니다.
- ⚠️ 비슷한 자동 생성 글을 그대로 여러 개 올리면 네이버가 유사문서·저품질로 판단할 수 있어요. 초안은 뼈대로만 쓰고, 표시된 자리에 본인 의견을 꼭 넣고, 하루 1~2개 정도로 나눠 올리세요.
- 블로그 프로필·상단 메뉴·모든 글 하단에 사이트 링크를 고정해 두면 꾸준히 유입돼요.

## 주의할 점

- **주가 데이터 이용 조건**: 네이버 차트 데이터는 공식 API가 아니라서 광고 수익이 나는 사이트에서 쓰는 것은 이용약관상 문제가 될 수 있고, 예고 없이 막힐 수도 있어요. 수익화 전에 공공데이터포털 '금융위원회_주식시세정보' API(무료, 상업적 이용 가능)로 바꾸는 것을 권장합니다 — `pipeline/sources/` 에 소스 하나만 추가하면 됩니다.
- 주당 지표는 **현재 주식 수**로 과거까지 계산하는 근사치예요 (유상증자·액면분할이 있던 종목은 과거 PER이 다소 어긋날 수 있음).
- 순이익은 비지배지분을 포함한 연결 당기순이익이에요.
- 모든 페이지에 "투자 권유 아님" 문구가 있습니다. 특정 종목을 "사라"고 표현하면 유사투자자문업 신고 대상이 될 수 있으니 블로그 글에서도 정보 전달 표현을 유지하세요.
