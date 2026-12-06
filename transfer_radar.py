from datetime import datetime, timedelta, timezone
import json
import os
import time
import urllib.parse
import feedparser
import requests

# ================= Kiin & Ruler 全功能情報雷達設定 =================
WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK")
STEAM_API_KEY = os.environ.get("STEAM_API_KEY", "")  # 未來若申請 Steam API 可放進 GitHub Secrets
MAX_AGE_HOURS = 2

# 1. 直播頻道設定（已啟用）
STREAM_CHANNELS = {
    "Kiin": {"platform": "chzzk", "channel_id": "8290089b4cc92dab6240054444cc17cc"},
    "Ruler": {"platform": "soop", "channel_id": "pwh9811"},
}

# 2. 【預留】Steam 遊戲動態偵測（未來拿到 17 位數 SteamID64 填入引號內即可啟用）
STEAM_IDS = {
    "Kiin": "",
    "Ruler": "",
}

PLAYER_QUERIES = {
    "Kiin": [
        '"Kiin" LoL when:1d',
        '"Kiin" LCK when:1d',
        '"기인" 롤 when:1d',
        '"김기인" LCK when:1d',
        '"기인" 이적 OR 루머 OR 펨코 when:1d',
        '"기인" 목격 OR 강연 OR 특강 OR 공항 OR 일본 when:1d',  # 新增：巧遇/演講/線下動態
    ],
    "Ruler": [
        '"Ruler" LoL when:1d',
        '"Ruler" LCK when:1d',
        '"룰러" 롤 when:1d',
        '"박재혁" 롤 when:1d',
        '"룰러" 이적 OR 루머 OR 펨코 when:1d',
        '"룰러" 목격 OR 강연 OR 특강 OR 공항 OR 일본 when:1d',  # 新增：巧遇/演講/線下動態
    ],
}

PLAYER_DISPLAY = {
    "Kiin": "Kiin (金기인)",
    "Ruler": "Ruler (朴재혁)",
}

MILITARY_KW = ["兵役", "入伍", "免役", "體檢", "military", "입대", "군대", "병역", "면제"]
EVENT_KW = ["목격", "실물", "강연", "특강", "대학교", "팬미팅", "공항", "일본", "巧遇", "演講", "見面會"]
TRANSFER_KW = [
    "轉會", "離隊", "續約", "加盟", "退役", "退休", "FA", "自由人", "官宣",
    "合約", "報價", "陣容", "重返", "leave", "join", "sign", "extend", "re-sign",
    "retire", "free agent", "roster", "contract", "official", "announce",
    "part ways", "이적", "재계약", "영입", "종료", "은퇴", "스토브리그", "로스터", "오피셜",
]
RUMOR_KW = ["爆料", "傳聞", "rumor", "leak", "펨코", "인벤", "찌라시", "썰"]
ALL_KEYWORDS = MILITARY_KW + EVENT_KW + TRANSFER_KW + RUMOR_KW
# ===============================================================

HISTORY_FILE = "notified_news.txt"
DASHBOARD_FILE = "dashboard_data.json"


def classify_tag(title):
    t = title.lower()
    if any(k.lower() in t for k in MILITARY_KW):
        return "兵役動態"
    if any(k.lower() in t for k in EVENT_KW):
        return "巧遇/活動"
    if any(k.lower() in t for k in RUMOR_KW):
        return "韓網爆料"
    if any(k.lower() in t for k in TRANSFER_KW):
        return "轉會情報"
    return "一般快訊"


def load_history():
    if not os.path.exists(HISTORY_FILE):
        return set()
    with open(HISTORY_FILE, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f)


def save_history(item_id):
    with open(HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(item_id + "\n")


def load_dashboard():
    if not os.path.exists(DASHBOARD_FILE):
        return {"last_scan": "", "streams": {}, "news": []}
    try:
        with open(DASHBOARD_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if "streams" not in data:
                data["streams"] = {}
            return data
    except Exception:
        return {"last_scan": "", "streams": {}, "news": []}


def save_dashboard(data):
    data["news"] = data["news"][:50]
    with open(DASHBOARD_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def send_discord(title, link, tw_pub_str, player_label, lang_tag, category_tag):
    if not WEBHOOK_URL:
        return
    color_map = {
        "兵役動態": 15158332,  # 紅色
        "巧遇/活動": 3447003,   # 藍色
        "韓網爆料": 10181046,  # 紫色
    }
    color = color_map.get(category_tag, 16766720)  # 預設金色
    data = {
        "content": f"⚡ **【{player_label}｜{category_tag}｜{lang_tag}】** 偵測到最新動態！",
        "embeds": [{
            "title": title,
            "url": link,
            "color": color,
            "footer": {"text": f"發布時間 (台灣時間)：{tw_pub_str}"},
        }],
    }
    requests.post(WEBHOOK_URL, json=data)


def check_streams(notified_links, dashboard_data):
    headers = {"User-Agent": "Mozilla/5.0"}
    for player, cfg in STREAM_CHANNELS.items():
        cid = cfg.get("channel_id", "").strip()
        platform = cfg.get("platform", "")
        if not cid:
            dashboard_data["streams"][player] = {"is_live": False, "url": ""}
            continue

        is_live = False
        stream_url = ""
        stream_title = ""

        try:
            if platform == "chzzk":
                stream_url = f"https://chzzk.naver.com/live/{cid}"
                api = f"https://api.chzzk.naver.com/polling/v2/channels/{cid}/live-status"
                res = requests.get(api, headers=headers, timeout=8).json()
                content = res.get("content") or {}
                if content.get("status") == "OPEN":
                    is_live = True
                    stream_title = content.get("liveTitle", "Chzzk 直播中")
            elif platform == "soop":
                stream_url = f"https://play.sooplive.co.kr/{cid}"
                api = f"https://bjapi.afreecatv.com/api/{cid}/station"
                res = requests.get(api, headers=headers, timeout=8).json()
                if res.get("broad"):
                    is_live = True
                    stream_title = res["broad"].get("broad_title", "SOOP 直播中")
        except Exception as e:
            print(f"[{player}] 直播狀態檢查略過：{e}")

        dashboard_data["streams"][player] = {
            "is_live": is_live,
            "url": stream_url,
            "title": stream_title,
        }

        if is_live and WEBHOOK_URL:
            live_key = f"LIVE_{player}_{datetime.now(timezone.utc).strftime('%Y-%m-%d_%H')}"
            if live_key not in notified_links:
                requests.post(WEBHOOK_URL, json={
                    "content": f"🔴 **【{PLAYER_DISPLAY[player]} 開台啦！】** 正在 {platform.upper()} 直播中！",
                    "embeds": [{"title": stream_title, "url": stream_url, "color": 65280}]
                })
                save_history(live_key)
                notified_links.add(live_key)


def check_steam(notified_links):
    """預留的 Steam 遊戲狀態偵測引擎（需填入 STEAM_API_KEY 與 STEAM_IDS 才會啟動）"""
    if not STEAM_API_KEY:
        return
    for player, sid in STEAM_IDS.items():
        if not sid.strip():
            continue
        try:
            url = f"http://api.steampowered.com/ISteamUser/GetPlayerSummaries/v0002/?key={STEAM_API_KEY}&steamids={sid}"
            res = requests.get(url, timeout=8).json()
            players = res.get("response", {}).get("players", [])
            if players and players[0].get("gameextrainfo"):
                game_name = players[0]["gameextrainfo"]
                game_key = f"STEAM_{player}_{game_name}_{datetime.now(timezone.utc).strftime('%Y-%m-%d_%H')}"
                if game_key not in notified_links and WEBHOOK_URL:
                    requests.post(WEBHOOK_URL, json={
                        "content": f"🎮 **【{PLAYER_DISPLAY[player]} 私下開玩啦！】** 正在 Steam 上遊玩：**{game_name}**"
                    })
                    save_history(game_key)
                    notified_links.add(game_key)
        except Exception as e:
            print(f"[{player}] Steam 狀態檢查略過：{e}")


def check_news():
    notified_links = load_history()
    dashboard_data = load_dashboard()
    new_count = 0
    now_utc = datetime.now(timezone.utc)
    tw_tz = timezone(timedelta(hours=8))
    now_tw_str = now_utc.astimezone(tw_tz).strftime("%Y-%m-%d %H:%M:%S")

    # 1. 檢查直播與 Steam 遊戲狀態
    check_streams(notified_links, dashboard_data)
    check_steam(notified_links)

    # 2. 巡邏新聞、論壇爆料與巧遇/活動
    sources = [
        ("韓媒/論壇", "hl=ko&gl=KR&ceid=KR:ko"),
        ("國際外電", "hl=en-US&gl=US&ceid=US:en"),
        ("中文報導", "hl=zh-TW&gl=TW&ceid=TW:zh-Hant"),
    ]

    for player_key, queries in PLAYER_QUERIES.items():
        player_label = PLAYER_DISPLAY[player_key]
        for q in queries:
            encoded_q = urllib.parse.quote(q)
            for lang_tag, region_param in sources:
                if any("\uac00" <= ch <= "\ud7a3" for ch in q) and lang_tag != "韓媒/論壇":
                    continue
                if not any("\uac00" <= ch <= "\ud7a3" for ch in q) and lang_tag == "韓媒/論壇":
                    continue

                rss_url = f"https://news.google.com/rss/search?q={encoded_q}&{region_param}"
                feed = feedparser.parse(rss_url)

                valid_entries = [e for e in feed.entries[:30] if e.get("published_parsed")]
                valid_entries.sort(key=lambda e: e.published_parsed, reverse=True)

                for entry in valid_entries:
                    pub_utc = datetime.fromtimestamp(time.mktime(entry.published_parsed), tz=timezone.utc)
                    age_hours = (now_utc - pub_utc).total_seconds() / 3600

                    if age_hours > MAX_AGE_HOURS:
                        continue

                    title = entry.title
                    link = entry.link

                    if link in notified_links:
                        continue

                    if any(kw.lower() in title.lower() for kw in ALL_KEYWORDS):
                        tw_pub_str = pub_utc.astimezone(tw_tz).strftime("%Y-%m-%d %H:%M")
                        category_tag = classify_tag(title)
                        print(f"[{category_tag}][{lang_tag}] 發現即時情報：{title}")
                        send_discord(title, link, tw_pub_str, player_label, lang_tag, category_tag)
                        save_history(link)
                        notified_links.add(link)

                        dashboard_data["news"].insert(
                            0,
                            {
                                "player": player_key,
                                "player_label": player_label,
                                "category": category_tag,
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
