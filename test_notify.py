import os
import json
import requests
from datetime import datetime, timezone, timedelta

DISCORD_WEBHOOK = (os.environ.get("DISCORD_WEBHOOK") or "").strip()
RIOT_API_KEY = (os.environ.get("RIOT_API_KEY") or "").strip()
HEADERS = {"X-Riot-Token": RIOT_API_KEY}

# 追蹤名單：可自由新增多個大小帳（從 OP.GG 職業選手頁面複製最新 ID 貼在這裡即可）
PLAYERS = [
    {"name": "Ruler (帳號1)", "gameName": "귀찮게하지마", "tagLine": "KR3"},
    {"name": "Kiin (帳號1)", "gameName": "kiin", "tagLine": "KR1"}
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

def get_puuid(game_name, tag_line):
    url = f"https://asia.api.riotgames.com/riot/account/v1/accounts/by-riot-id/{game_name}/{tag_line}"
    res = requests.get(url, headers=HEADERS)
    if res.status_code == 200:
        return res.json().get("puuid")
    return None

def get_latest_match_id(puuid):
    url = f"https://asia.api.riotgames.com/lol/match/v5/matches/by-puuid/{puuid}/ids?start=0&count=1"
    res = requests.get(url, headers=HEADERS)
    if res.status_code == 200 and res.json():
        return res.json()[0]
    return None

def get_match_detail(match_id, target_puuid):
    url = f"https://asia.api.riotgames.com/lol/match/v5/matches/{match_id}"
    res = requests.get(url, headers=HEADERS)
    if res.status_code != 200:
        return None
    data = res.json()["info"]
    
    # 換算遊戲結束的台灣時間
    end_timestamp = data.get("gameEndTimestamp", 0) / 1000
    tw_tz = timezone(timedelta(hours=8))
    end_time_str = datetime.fromtimestamp(end_timestamp, tz=tw_tz).strftime("%Y-%m-%d %H:%M")

    for p in data["participants"]:
        if p["puuid"] == target_puuid:
            win = "🏆 勝利" if p["win"] else "💀 落敗"
            champ = p["championName"]
            kda = f"{p['kills']}/{p['deaths']}/{p['assists']}"
            mode = data["gameMode"]
            duration_min = data["gameDuration"] // 60
            return f"**{win}** | 英雄：`{champ}` | KDA：`{kda}` | 模式：{mode}（{duration_min}分鐘）\n🕒 對戰時間：`{end_time_str}`"
    return None

def main():
    state = load_state()
    updated = False

    for player in PLAYERS:
        name = player["name"]
        puuid = get_puuid(player["gameName"], player["tagLine"])
        if not puuid:
            continue

        latest_match = get_latest_match_id(puuid)
        if not latest_match:
            continue

        if state.get(name) != latest_match:
            detail = get_match_detail(latest_match, puuid)
            if detail:
                msg = {
                    "username": "LCK 韓服偷練雷達",
                    "content": f"🚨 **{name} 剛結束一場韓服對戰！**\n{detail}\n對戰編號：`{latest_match}`"
                }
                requests.post(DISCORD_WEBHOOK, json=msg)
                state[name] = latest_match
                updated = True

    if updated:
        save_state(state)

if __name__ == "__main__":
    main()
