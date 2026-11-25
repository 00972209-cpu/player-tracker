import os
import urllib.parse
import feedparser
import requests

# ================= Kiin & Ruler 專屬雷達設定 =================
WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK")

# 使用精準搜尋詞（加上 LoL / LCK / Gen.G 等前綴，避免抓到「尺」的無關新聞）
PLAYER_QUERIES = {
    "Kiin (金기인)": [
        '"Kiin" LoL',
        '"Kiin" LCK',
        '"기인" 롤',  # 韓文：Kiin LoL
        '"김기인" LCK',  # 韓文：本名金基仁 LCK
    ],
    "Ruler (朴재혁)": [
        '"Ruler" LoL',
        '"Ruler" LCK',
        '"룰러" 롤',  # 韓文：Ruler LoL
        '"박재혁" 롤',  # 韓文：本名朴載赫 LoL
    ],
}

# 涵蓋「中、英、韓」三語的轉會、合約、兵役、退役關鍵字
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
    # 韓文（第一手 LCK 韓媒用字）
    "이적",  # 轉會
    "재계약",  # 續約
    "영입",  # 引進/加盟
    "종료",  # 合約結束
    "입대",  # 入伍
    "군대",  # 軍隊/兵役
    "은퇴",  # 退役
    "스토브리그",  # 轉會期 (Stove League)
    "로스터",  # 陣容名單
    "오피셜",  # 官宣 (Official)
]
# ============================================================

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
            f"🚨 **【{player}｜{lang_tag}】** 偵測到轉會 / 兵役 / 動態快訊！"
        ),
        "embeds": [{
            "title": title,
            "url": link,
            "color": 16766720,  # Gen.G 金色系邊框
            "footer": {"text": f"發布時間：{published}"},
        }],
    }
    requests.post(WEBHOOK_URL, json=data)


def check_news():
    notified_links = load_history()
    new_count = 0

    # 三大語系來源：韓國第一手(ko)、國際外電(en)、繁體中文(zh-TW)
    sources = [
        ("韓媒快訊", "hl=ko&gl=KR&ceid=KR:ko"),
        ("國際外電", "hl=en-US&gl=US&ceid=US:en"),
        ("中文報導", "hl=zh-TW&gl=TW&ceid=TW:zh-Hant"),
    ]

    for player, queries in PLAYER_QUERIES.items():
        for q in queries:
            encoded_q = urllib.parse.quote(q)
            for lang_tag, region_param in sources:
                # 韓文搜尋詞只跑韓媒，英文搜尋詞跑國際與中文，加快掃描速度
                if any("\uac00" <= ch <= "\ud7a3" for ch in q) and lang_tag != "韓媒快訊":
                    continue
                if not any("\uac00" <= ch <= "\ud7a3" for ch in q) and lang_tag == "韓媒快訊":
                    continue

                rss_url = f"https://news.google.com/rss/search?q={encoded_q}&{region_param}"
                feed = feedparser.parse(rss_url)

                for entry in feed.entries[:6]:  # 每個來源檢查最新 6 則
                    title = entry.title
                    link = entry.link
                    published = entry.get("published", "剛剛")

                    if link in notified_links:
                        continue

                    if any(kw.lower() in title.lower() for kw in KEYWORDS):
                        print(f"[{lang_tag}] 發現新情報：{title}")
                        send_discord(title, link, published, player, lang_tag)
                        save_history(link)
                        notified_links.add(link)
                        new_count += 1

    print(f"掃描完成！本次共推播 {new_count} 則 Kiin / Ruler 最新情報。")


if __name__ == "__main__":
    check_news()
