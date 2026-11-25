from datetime import datetime, timedelta, timezone
import os
import time
import urllib.parse
import feedparser
import requests

# ================= Kiin & Ruler 專屬即時雷達設定 =================
WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK")

# 只推播「幾小時內」發布的新聞（設為 2 代表超過 2 小時前的舊聞一律不發）
MAX_AGE_HOURS = 2

PLAYER_QUERIES = {
    "Kiin (金기인)": [
        '"Kiin" LoL when:1d',
        '"Kiin" LCK when:1d',
        '"기인" 롤 when:1d',
        '"김기인" LCK when:1d',
    ],
    "Ruler (朴재혁)": [
        '"Ruler" LoL when:1d',
        '"Ruler" LCK when:1d',
        '"룰러" 롤 when:1d',
        '"박재혁" 롤 when:1d',
    ],
}

KEYWORDS = [
    # 中文
    "轉會",
    "離隊",
    "續約",
    "加盟",
    "兵役",
    "入伍",
    "免役",
    "體檢",
    "退役",
    "退休",
    "FA",
    "自由人",
    "官宣",
    "合約",
    "報價",
    "陣容",
    "重返",
    # 英文
    "leave",
    "join",
    "sign",
    "extend",
    "re-sign",
    "military",
    "retire",
    "free agent",
    "roster",
    "contract",
    "official",
    "announce",
    "part ways",
    # 韓文
    "이적",
    "재계약",
    "영입",
    "종료",
    "입대",
    "군대",
    "은퇴",
    "스토브리그",
    "로스터",
    "오피셜",
]
# ===============================================================

HISTORY_FILE = "notified_news.txt"


def load_history():
    if not os.path.exists(HISTORY_FILE):
        return set()
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f)


def save_history(link):
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(link + "\n")


def send_discord(title, link, tw_pub_str, player, lang_tag):
    data = {
        "content": (
            f"⚡ **【{player}｜{lang_tag} 即時快訊】** 偵測到最新動態！"
        ),
        "embeds": [{
            "title": title,
            "url": link,
            "color": 16766720,
            "footer": {"text": f"新聞發布時間 (台灣時間)：{tw_pub_str}"},
        }],
    }
    requests.post(WEBHOOK_URL, json=data)


def check_news():
    notified_links = load_history()
    new_count = 0
    now_utc = datetime.now(timezone.utc)
    tw_tz = timezone(timedelta(hours=8))

    sources = [
        ("韓媒快訊", "hl=ko&gl=KR&ceid=KR:ko"),
        ("國際外電", "hl=en-US&gl=US&ceid=US:en"),
        ("中文報導", "hl=zh-TW&gl=TW&ceid=TW:zh-Hant"),
    ]

    for player, queries in PLAYER_QUERIES.items():
        for q in queries:
            encoded_q = urllib.parse.quote(q)
            for lang_tag, region_param in sources:
                if any("\uac00" <= ch <= "\ud7a3" for ch in q) and lang_tag != "韓媒快訊":
                    continue
                if not any("\uac00" <= ch <= "\ud7a3" for ch in q) and lang_tag == "韓媒快訊":
                    continue

                rss_url = f"https://news.google.com/rss/search?q={encoded_q}&{region_param}"
                feed = feedparser.parse(rss_url)

                # 1. 取出前 30 則，並強制依照「實際發布時間由新到舊」重新排序
                valid_entries = [
                    e for e in feed.entries[:30] if e.get("published_parsed")
                ]
                valid_entries.sort(
                    key=lambda e: e.published_parsed, reverse=True
                )

                for entry in valid_entries:
                    # 2. 計算新聞發布距離現在過了多久
                    pub_utc = datetime.fromtimestamp(
                        time.mktime(entry.published_parsed), tz=timezone.utc
                    )
                    age_hours = (now_utc - pub_utc).total_seconds() / 3600

                    # 超過 MAX_AGE_HOURS 的舊聞直接跳過！
                    if age_hours > MAX_AGE_HOURS:
                        continue

                    title = entry.title
                    link = entry.link

                    if link in notified_links:
                        continue

                    if any(kw.lower() in title.lower() for kw in KEYWORDS):
                        tw_pub_str = pub_utc.astimezone(tw_tz).strftime(
                            "%Y-%m-%d %H:%M"
                        )
                        print(
                            f"[{lang_tag}] 發現即時情報 ({age_hours:.1f}小時前)：{title}"
                        )
                        send_discord(
                            title, link, tw_pub_str, player, lang_tag
                        )
                        save_history(link)
                        notified_links.add(link)
                        new_count += 1

    print(f"掃描完成！本次共推播 {new_count} 則 {MAX_AGE_HOURS} 小時內的新情報。")


if __name__ == "__main__":
    check_news()
