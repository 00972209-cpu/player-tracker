def main():
    state = load_state()
    updated = False

    for player in PLAYERS:
        name = player["name"]
        puuid = get_puuid(player["gameName"], player["tagLine"])
        if not puuid:
            print(f"❌ 無法取得 {name} 的帳號資料（請檢查 Riot API Key 是否過期，或該 ID 已改名）")
            continue

        latest_match = get_latest_match_id(puuid)
        if not latest_match:
            print(f"⚠️ 已找到 {name} 帳號，但查無近期對戰紀錄")
            continue

        print(f"✅ 成功抓到 {name} 最新對戰編號：{latest_match}")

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
        else:
            print(f"ℹ️ {name} 的這場對戰已經通知過了，本次略過")

    if updated:
        save_state(state)
