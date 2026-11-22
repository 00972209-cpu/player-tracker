from datetime import datetime, timedelta, timezone
import os
import requests

# 從 GitHub 保險箱讀取你的 Discord 網址
webhook_url = os.environ.get("DISCORD_WEBHOOK")

# 取得台灣時間 (UTC+8)
tw_time = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S")

data = {
    "content": (
        f"☁️ **【雲端測試成功】** 現在時間 {tw_time}，這則訊息是從 GitHub"
        " 雲端主機發出的，就算你關掉電腦也能收到！"
    )
}

requests.post(webhook_url, json=data)
print("雲端發送完畢！")
