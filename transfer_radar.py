import os
import urllib.parse
import feedparser
import requests

# ================= 設定區（在這裡填入你要追蹤的選手） =================
WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK")

# 填入選手名字（可放中、英、韓文，例如 ["Faker", "Zeus", "Chovy"]）
PLAYER_NAMES = ["Faker", "Zeus", "Chovy"]

# 只要新聞標題出現以下任何一個字，就會立刻通知你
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
    "商討",
    "報價",
    "leave",
    "join",
    "sign",
    "extend",
    "military",
    "retire",
    "free agent",
]
# =================================================================

HISTORY_FILE = "notified_news.txt"


def load_history():
    if not os.path.exists(HISTORY_FILE):
        return set()
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f)


def save_history(link):
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(link + "\n")


def send_discord(title, link, published, player):
    data = {
        "content": f"🚨 **【{player} 情報快訊】** 偵測到關鍵動態！",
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

    for player in PLAYER_NAMES:
        query = urllib.parse.quote(player)
        # 同時掃描「繁體中文」與「英文國際快訊」兩個來源，搶在翻譯前第一時間抓到！
        rss_urls = [
            f"https://news.google.com/rss/search?q={query}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant",
            f"https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en",
        ]

        for rss_url in rss_urls:
            feed = feedparser.parse(rss_url)
            for entry in feed.entries[:8]:  # 檢查最新 8 則
                title = entry.title
                link = entry.link
                published = entry.get("published", "剛剛")

                if link in notified_links:
                    continue

                if any(kw.lower() in title.lower() for kw in KEYWORDS):
                    print(f"發現新情報：{title}")
                    send_discord(title, link, published, player)
                    save_history(link)
                    notified_links.add(link)
                    new_count += 1

    print(f"掃描完成，本次共推播 {new_count} 則新動態。")


if __name__ == "__main__":
    check_news()
