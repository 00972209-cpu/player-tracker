import os
import json
import requests

DISCORD_WEBHOOK = (os.environ.get("DISCORD_WEBHOOK") or "").strip()
RIOT_API_KEY = (os.environ.get("RIOT_API_KEY") or "").strip()
HEADERS = {"X-Riot-Token": RIOT_API_KEY}

# 追蹤名單（韓服帳號）
PLAYERS = [
    {"name": "Ruler", "gameName": "귀찮게하지마", "tagLine": "KR3"},
    {"name": "Kiin", "gameName": "kiin", "tagLine": "KR1"}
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
        return res.json().get("puuid"), 200
    return None, res.status_code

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
    for p in data["participants"]:
        if p["puuid"] == target_puuid:
            win = "🏆 勝利" if p["win"] else "💀 落敗"
            champ = p["championName"]
            kda = f"{p['kills']}/{p['deaths']}/{p['assists']}"
            mode = data["gameMode"]
            duration_min = data["gameDuration"] // 60
            return f"**{win}** | 英雄：`{champ}` | KDA：`{kda}` | 模式：{mode}（{duration_min}分鐘）"
    return None

def main():
    state = load_state()
    updated = False
    logs = []

    for player in PLAYERS:
        name = player["name"]
        puuid, status_code = get_puuid(player["gameName"], player["tagLine"])
        if not puuid:
            logs.append(f"❌ **{name}**：找不到帳號（錯誤碼 `{status_code}`，可能改名或金鑰無效）")
            continue

        latest_match = get_latest_match_id(puuid)
        if not latest_match:
            logs.append(f"⚠️ **{name}**：已連上帳號，但近期無任何對戰紀錄")
            continue

        detail = get_match_detail(latest_match, puuid)
        logs.append(f"✅ **{name}** 最新對戰：`{latest_match}`\n └ {detail}")

        if state.get(name) != latest_match:
            msg = {
                "username": "LCK 韓服偷練雷達",
                "content": f"🚨 **{name} 剛結束一場韓服對戰！**\n{detail}\n對戰編號：`{latest_match}`"
            }
            requests.post(DISCORD_WEBHOOK, json=msg)
            state[name] = latest_match
            updated = True

    if updated:
        save_state(state)

    # 測試診斷回報：每次執行都把目前檢查結果傳到 Discord（確認正常後可刪除這段）
    if logs:
        report = {
            "username": "系統診斷回報",
            "content": "🔍 **本次檢查結果報告：**\n" + "\n".join(logs)
        }
        requests.post(DISCORD_WEBHOOK, json=report)

if __name__ == "__main__":
    main()
