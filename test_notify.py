import os
import requests
from datetime import datetime, timezone, timedelta

# 讀取剛剛存在 GitHub 保險箱裡的 DC 網址
webhook_url = os.environ.get("DISCORD_WEBHOOK")

# 取得目前台灣時間 (UTC+8)
tw_time = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S")

# 要傳送到 DC 的內容
message = {
    "username": "Ruler & Kiin 情報雷達",
    "content": f"✅ **雲端測試成功！**\n現在台灣時間是：`{tw_time}`\n即使你的電腦關機，這個通知系統依然在雲端正常運作中！"
}

# 發送通知
response = requests.post(webhook_url, json=message)
print("發送狀態碼:", response.status_code)
