# آیدی گروه‌ها رو نشون می‌ده:  pip install telethon && python list_chats.py
from telethon.sync import TelegramClient
from telethon.sessions import StringSession

session = input("session: ")
with TelegramClient(StringSession(session), int(input("api_id: ")), input("api_hash: ")) as client:
    for dialog in client.iter_dialogs():
        if dialog.is_group:
            print(dialog.id, dialog.name)
