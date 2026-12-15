import os
import time
import json
import requests
import xml.etree.ElementTree as ET
from urllib.parse import quote
from datetime import datetime, timezone, timedelta

DISCORD_WEBHOOK = (os.environ.get("DISCORD_WEBHOOK") or "").strip()
RIOT_API_KEY = (os.environ.get("RIOT_API_KEY") or "").strip()
HEADERS = {"X-Riot-Token": RIOT_API_KEY}

# 1. 韓服認證大小帳名單
PLAYERS = [
    {"name": "Ruler (主帳)", "gameName": "귀찮게하지마", "tagLine": "KR3"},
    {"name": "Ruler (0525帳)", "gameName": "Ruler", "tagLine": "0525"},
    {"name": "Kiin (主帳)", "gameName": "kiin", "tagLine": "KR1"},
    {"name": "Kiin (打野不順眼帳)", "gameName": "아정글맘에안드네", "tagLine": "KR1"},
    {"name": "Kiin (巧克力派帳)", "gameName": "빅파이초코파이", "tagLine": "KR1"},
    {"name": "Kiin (石頭人帳)", "gameName": "나는돌거북", "tagLine": "KR1"}
]

# 2. 新聞監控關鍵字（涵蓋韓文與中文轉會、動態、比賽新聞）
NEWS_KEYWORDS = [
    "젠지 룰러",   # Gen.G Ruler 韓文新聞
    "한화 기인",   # HLE Kiin 韓文新聞
    "LCK Ruler",
    "LCK Kiin"
]

STATE_FILE = "last_matches.json"

def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

# --- 模組 A：英雄聯盟韓服戰績監控 ---
def check_lol_matches(state):
    updated = False
    for player in PLAYERS:
        name = player["name"]
        url = f"https://asia.api.riotgames.com/riot/account/v1/accounts/by-riot-id/{quote(player['gameName'])}/{quote(player['tagLine'])}"
        res = requests.get(url, headers=HEADERS)
        if res.status_code != 200:
            continue
        puuid = res.json().get("puuid")

        m_url = f"https://asia.api.riotgames.com/lol/match/v5/matches/by-puuid/{puuid}/ids?start=0&count=1"
        m_res = requests.get(m_url, headers=HEADERS)
        if m_res.status_code != 200 or not m_res.json():
            continue
        latest_match = m_res.json()[0]

        if state.get(f"lol_{name}") != latest_match:
            d_url = f"https://asia.api.riotgames.com/lol/match/v5/matches/{latest_match}"
            d_res = requests.get(d_url, headers=HEADERS)
            if d_res.status_code == 200:
                data = d_res.json()["info"]
                end_ts = data.get("gameEndTimestamp", 0) / 1000
                tw_time = datetime.fromtimestamp(end_ts, tz=timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M")
                for p in data["participants"]:
                    if p["puuid"] == puuid:
                        win = "🏆 勝利" if p["win"] else "💀 落敗"
                        champ = p["championName"]
                        kda = f"{p['kills']}/{p['deaths']}/{p['assists']}"
                        dur = data["gameDuration"] // 60
                        msg = {
                            "username": "LCK 韓服偷練雷達",
                            "content": f"🚨 **{name} 剛結束一場韓服對戰！**\n**{win}** | 英雄：`{champ}` | KDA：`{kda}`（{dur}分鐘）\n🕒 對戰時間：`{tw_time}`"
                        }
                        requests.post(DISCORD_WEBHOOK, json=msg)
                        state[f"lol_{name}"] = latest_match
                        updated = True
    return updated

# --- 模組 B：Ruler SOOP 開播監控 ---
def check_soop_live(state):
    updated = False
    bj_id = "pwh9811"  # Ruler 官方 SOOP 頻道 ID
    url = f"https://chapi.sooplive.co.kr/api/{bj_id}/station"
    try:
        res = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        if res.status_code == 200:
            data = res.json()
            broad = data.get("broad")
            is_live = broad is not None
            broad_no = str(broad.get("broad_no")) if is_live else ""

            if is_live and state.get("soop_ruler") != broad_no:
                title = broad.get("broad_title", "Ruler 直播中")
                msg = {
                    "username": "LCK 開播雷達",
                    "content": f"🔴 **Ruler 在 SOOP 開直播啦！**\n📺 標題：{title}\n🔗 立即觀看：https://play.sooplive.co.kr/{bj_id}/{broad_no}"
                }
                requests.post(DISCORD_WEBHOOK, json=msg)
                state["soop_ruler"] = broad_no
                updated = True
    except Exception as e:
        print("SOOP 檢查略過:", e)
    return updated

# --- 模組 C：最新韓文/中文新聞監控 ---
def check_news(state):
    updated = False
    seen_links = state.get("seen_news", [])
    new_links = list(seen_links)

    for kw in NEWS_KEYWORDS:
        rss_url = f"https://news.google.com/rss/search?q={quote(kw)}+when:1d&hl=ko&gl=KR&ceid=KR:ko"
        try:
            res = requests.get(rss_url, timeout=10)
            if res.status_code == 200:
                root = ET.fromstring(res.text)
                for item in root.findall(".//item")[:2]:  # 每個關鍵字每次最多抓最新 2 則
                    title = item.find("title").text
                    link = item.find("link").text
                    if link not in new_links:
                        msg = {
                            "username": "LCK 情報新聞雷達",
                            "content": f"📰 **最新選手新聞（關鍵字：{kw}）**\n**{title}**\n🔗 {link}"
                        }
                        requests.post(DISCORD_WEBHOOK, json=msg)
                        new_links.append(link)
                        updated = True
        except Exception as e:
            print("新聞檢查略過:", e)

    if updated:
        # 只保留最近 100 則看過的新聞網址，避免檔案無限變大
        state["seen_news"] = new_links[-100:]
    return updated

def main():
    state = load_state()
    
    # 戰績與新聞在每次啟動時檢查一次（每 5 分鐘）
    u1 = check_lol_matches(state)
    u3 = check_news(state)
    if u1 or u3:
        save_state(state)

    # 開播雷達進入「15 秒極速盯梢模式」（持續巡邏 4 分半鐘，共 18 次）
    for _ in range(18):
        if check_soop_live(state):
            save_state(state)
        time.sleep(15)

if __name__ == "__main__":
    main()
