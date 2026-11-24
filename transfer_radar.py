import os
import urllib.parse
import feedparser
import requests

WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK")

# ================= 專屬追蹤名單（中/英/韓三語精準搜尋） =================
PLAYERS = [
    {
        "name": "Kiin",
        "queries": ["Kiin LoL", "기인 LCK", "김기인"],
    },
    {
        "name": "Ruler",
        "queries": ["Ruler LoL", "룰러 LCK", "박재혁"],
    },
    {
        "name": "Zeus",
        "queries": ["Zeus LoL", "제우스 LCK", "최우제"],
    },
]

# ================= 轉會・兵役・退役三語關鍵字庫 =================
KEYWORDS = [
    # 繁體中文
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
    "自由人",
    "官宣",
    "合約",
    "報價",
    "商討",
    "戰隊",
    # 英文國際快訊
    "FA",
    "free agent",
    "leave",
    "join",
    "sign",
    "re-sign",
    "extend",
    "military",
    "enlist",
    "retire",
    "official",
    "contract",
    "roster",
    # 韓文第一手電競報導（最快消息來源！）
    "이적",
    "재계약",
    "계약",
    "종료",
    "영입",
    "군대",
    "병역",
    "입대",
    "면제",
    "은퇴",
    "오피셜",
    "스토브리그",
    "거취",
]
# ================================================================

HISTORY_FILE = "notified_news.txt"


def load_history():
    if not os.path.exists(HISTORY_FILE):
        return set()
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f)


def save_history(link):
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(link + "\n")


def send_discord(title, link, published, player, lang_tag):
    data = {
        "content": (
            f"🚨 **【{player} 情報快訊｜{lang_tag}】** 偵測到關鍵動態！"
        ),
        "embeds": [{
            "title": title,
            "url": link,
            "color": 15158332,  # 醒目的紅色邊框
            "footer": {"text": f"發布時間：{published}"},
        }],
    }
    requests.post(WEBHOOK_URL, json=data)


def check_news():
    notified_links = load_history()
    new_count = 0

    for player in PLAYERS:
        p_name = player["name"]
        # 對應三種語言的 Google News 伺服器：繁中、英文、韓文第一手
        sources = [
            (
                player["queries"][0],
                "hl=zh-TW&gl=TW&ceid=TW:zh-Hant",
                "中文報導",
            ),
            (player["queries"][0], "hl=en-US&gl=US&ceid=US:en", "英文快訊"),
            (player["queries"][1], "hl=ko&gl=KR&ceid=KR:ko", "韓國首發"),
            (player["queries"][2], "hl=ko&gl=KR&ceid=KR:ko", "韓國首發(本名)"),
        ]

        for q_text, locale, lang_tag in sources:
            query = urllib.parse.quote(q_text)
            rss_url = f"https://news.google.com/rss/search?q={query}&{locale}"
            feed = feedparser.parse(rss_url)

            for entry in feed.entries[:6]:  # 每個來源檢查最新 6 則
                title = entry.title
                link = entry.link
                published = entry.get("published", "剛剛")

                if link in notified_links:
                    continue

                if any(kw.lower() in title.lower() for kw in KEYWORDS):
                    print(f"發現 [{p_name}] 新情報 ({lang_tag})：{title}")
                    send_discord(title, link, published, p_name, lang_tag)
                    save_history(link)
                    notified_links.add(link)
                    new_count += 1

    print(f"掃描完成，本次共推播 {new_count} 則新動態。")


if __name__ == "__main__":
    check_news()
