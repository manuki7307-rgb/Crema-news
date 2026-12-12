import os
import json
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
import google.generativeai as genai

KST = timezone(timedelta(hours=9))
now_str = datetime.now(KST).strftime("%Y.%m.%d (%a) %H:%M 기준")

DOMESTIC_FEEDS = [
    "https://www.yonhapnewstv.co.kr/browse/feed/",
    "https://fs.jtbc.co.kr/RSS/newsflash.xml",
]

GLOBAL_FEEDS = [
    "https://feeds.bbci.co.uk/news/world/rss.xml",
    "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
]

def parse_rss(urls, limit=12):
    items = []
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                xml_data = resp.read()
            root = ET.fromstring(xml_data)
            for item in root.findall(".//item")[:limit]:
                title = (item.findtext("title") or "").strip()
                desc = (item.findtext("description") or "").strip()
                if title:
                    items.append(f"- {title}: {desc[:200]}")
        except Exception as e:
            print(f"Feed error ({url}): {e}")
    return "\n".join(items[:20])

domestic_raw = parse_rss(DOMESTIC_FEEDS)
global_raw = parse_rss(GLOBAL_FEEDS)

genai.configure(api_key=os.environ["GEMINI_API_KEY"])
model = genai.GenerativeModel("gemini-2.5-flash")

prompt = f"""
다음은 방금 수집된 국내 및 해외 최신 뉴스 목록이다.
중복되거나 가십성 기사를 제외하고 가장 중요도가 높은 종합 뉴스를 골라
**국내 뉴스 3개, 해외 뉴스 2개**로 정리해라.

출력은 반드시 아래 JSON 형식만 반환하고 마크다운 코드블록(```)은 쓰지 마라:
{{
  "domestic": [
    {{"title": "기사 핵심 제목 (한 줄)", "summary": "배경과 핵심 내용을 담은 3~4문장의 상세한 한국어 요약", "source": "언론사/분야"}}
  ],
  "global": [
    {{"title": "해외 기사 한국어 핵심 제목", "summary": "배경과 핵심 내용을 담은 3~4문장의 상세한 한국어 요약", "source": "외신명/지역"}}
  ]
}}

[국내 뉴스 후보]
{domestic_raw}

[해외 뉴스 후보]
{global_raw}
"""

response = model.generate_content(prompt)
raw_text = response.text.strip()
if raw_text.startswith("```"):
    raw_text = raw_text.strip("`").replace("json", "", 1).strip()

data = json.loads(raw_text)

def render_cards(articles, start_idx):
    html_blocks = []
    for idx, art in enumerate(articles, start=start_idx):
        html_blocks.append(f"""
        <article class="card">
            <div class="meta">#{idx} · {art.get('source', '')}</div>
            <h2>{art.get('title', '')}</h2>
            <p>{art.get('summary', '')}</p>
        </article>
        """)
    return "\n".join(html_blocks)

domestic_html = render_cards(data.get("domestic", [])[:3], 1)
global_html = render_cards(data.get("global", [])[:2], 4)

final_html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Crema News Brief</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    background-color: #FFFFFF;
    color: #000000;
    font-family: "Noto Serif KR", "NanumMyeongjo", serif;
    padding: 28px 32px 60px 32px;
    line-height: 1.65;
  }}
  header {{
    border-bottom: 3px solid #000000;
    padding-bottom: 12px;
    margin-bottom: 22px;
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
  }}
  header h1 {{
    font-size: 26px;
    font-weight: 900;
    letter-spacing: -0.5px;
  }}
  header .time {{
    font-size: 16px;
    font-weight: 700;
  }}
  .section-label {{
    display: inline-block;
    background: #000000;
    color: #FFFFFF;
    font-size: 15px;
    font-weight: 700;
    padding: 4px 12px;
    margin: 10px 0 14px 0;
  }}
  .card {{
    border-bottom: 1.5px solid #000000;
    padding-bottom: 18px;
    margin-bottom: 18px;
  }}
  .card:last-child {{
    border-bottom: none;
  }}
  .meta {{
    font-size: 15px;
    font-weight: 700;
    margin-bottom: 4px;
  }}
  .card h2 {{
    font-size: 22px;
    font-weight: 900;
    line-height: 1.35;
    margin-bottom: 8px;
  }}
  .card p {{
    font-size: 18.5px;
    font-weight: 500;
    word-break: keep-all;
  }}
</style>
</head>
<body>
  <header>
    <h1>오늘의 주요 뉴스 TOP 5</h1>
    <div class="time">{now_str}</div>
  </header>

  <div class="section-label">국내 종합 뉴스 (3)</div>
  {domestic_html}

  <div class="section-label">해외 종합 뉴스 (2)</div>
  {global_html}
</body>
</html>
"""

os.makedirs("docs", exist_ok=True)
with open("docs/index.html", "w", encoding="utf-8") as f:
    f.write(final_html)
print("Successfully generated docs/index.html")
