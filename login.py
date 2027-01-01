# یک بار روی گوشی/کامپیوتر خودت اجرا کن:  pip install telethon && python login.py
from telethon.sync import TelegramClient
from telethon.sessions import StringSession

api_id = int(input("api_id: "))
api_hash = input("api_hash: ").strip()
with TelegramClient(StringSession(), api_id, api_hash) as client:     # شماره و کد رو می‌پرسه
    print("\nTG_SESSION (به هیچ‌کس نده):\n")
    print(client.session.save())
    print("\nآیدی عددی خودت:", client.get_me().id)
