import asyncio

from mailbox import Mailbox

CODE = "4821"


async def main():
    box = Mailbox()
    try:
        addr = await box.create()
        print("skrzynka:", addr)
        if box.provider == "mailslurp":
            r = await box.client.post("/emails", json={
                "inboxId": box.inbox_id,
                "to": [addr],
                "subject": "Kod weryfikacyjny " + CODE,
                "body": "Twoj kod to " + CODE,
            })
            print("wysylka:", r.status_code)
        print("czekam na kod...")
        print("kod:", await box.wait_code(timeout=90, interval=3))
    finally:
        await box.close()


asyncio.run(main())
