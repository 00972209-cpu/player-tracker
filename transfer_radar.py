from datetime import datetime, timedelta, timezone
import json
import os
import time
import urllib.parse
import feedparser
import requests

# ================= Kiin & Ruler 專屬即時雷達設定 =================
WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK")
MAX_AGE_HOURS = 2

PLAYER_QUERIES = {
    "Kiin": [
        '"Kiin" LoL when:1d',
        '"Kiin" LCK when:1d',
        '"기인" 롤 when:1d',
        '"김기인" LCK when:1d',
    ],
    "Ruler": [
        '"Ruler" LoL when:1d',
        '"Ruler" LCK when:1d',
        '"룰러" 롤 when:1d',
        '"박재혁" 롤 when:1d',
    ],
}

PLAYER_DISPLAY = {
    "Kiin": "Kiin (金기인)",
    "Ruler": "Ruler (朴재혁)",
}

KEYWORDS = [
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
DASHBOARD_FILE = "dashboard_data.json"


def load_history():
    if not os.path.exists(HISTORY_FILE):
        return set()
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f)


def save_history(link):
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(link + "\n")


def load_dashboard():
    if not os.path.exists(DASHBOARD_FILE):
        return {"last_scan": "", "news": []}
    try:
        with open(DASHBOARD_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"last_scan": "", "news": []}


def save_dashboard(data):
    # 最多保留最新 50 則動態在網頁上，避免檔案過大
    data["news"] = data["news"][:50]
    with open(DASHBOARD_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def send_discord(title, link, tw_pub_str, player_label, lang_tag):
    if not WEBHOOK_URL:
        return
    data = {
        "content": (
            f"⚡ **【{player_label}｜{lang_tag} 即時快訊】** 偵測到最新動態！"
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
    dashboard_data = load_dashboard()
    new_count = 0
    now_utc = datetime.now(timezone.utc)
    tw_tz = timezone(timedelta(hours=8))
    now_tw_str = now_utc.astimezone(tw_tz).strftime("%Y-%m-%d %H:%M:%S")

    sources = [
        ("韓媒快訊", "hl=ko&gl=KR&ceid=KR:ko"),
        ("國際外電", "hl=en-US&gl=US&ceid=US:en"),
        ("中文報導", "hl=zh-TW&gl=TW&ceid=TW:zh-Hant"),
    ]

    for player_key, queries in PLAYER_QUERIES.items():
        player_label = PLAYER_DISPLAY[player_key]
        for q in queries:
            encoded_q = urllib.parse.quote(q)
            for lang_tag, region_param in sources:
                if any("\uac00" <= ch <= "\ud7a3" for ch in q) and lang_tag != "韓媒快訊":
                    continue
                if not any("\uac00" <= ch <= "\ud7a3" for ch in q) and lang_tag == "韓媒快訊":
                    continue

                rss_url = f"https://news.google.com/rss/search?q={encoded_q}&{region_param}"
                feed = feedparser.parse(rss_url)

                valid_entries = [
                    e for e in feed.entries[:30] if e.get("published_parsed")
                ]
                valid_entries.sort(
                    key=lambda e: e.published_parsed, reverse=True
                )

                for entry in valid_entries:
                    pub_utc = datetime.fromtimestamp(
                        time.mktime(entry.published_parsed), tz=timezone.utc
                    )
                    age_hours = (now_utc - pub_utc).total_seconds() / 3600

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
                        print(f"[{lang_tag}] 發現即時情報：{title}")
                        send_discord(
                            title, link, tw_pub_str, player_label, lang_tag
                        )
                        save_history(link)
                        notified_links.add(link)

                        # 寫入儀表板最新動態最上方
                        dashboard_data["news"].insert(
                            0,
                            {
                                "player": player_key,
                                "player_label": player_label,
                                "lang": lang_tag,
                                "title": title,
                                "link": link,
                                "published": tw_pub_str,
                            },
                        )
                        new_count += 1

    dashboard_data["last_scan"] = now_tw_str
    save_dashboard(dashboard_data)
    print(f"掃描完成！本次共推播 {new_count} 則新情報，並已同步更新儀表板資料。")


if __name__ == "__main__":
    check_news()
