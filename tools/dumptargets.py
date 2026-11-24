import asyncio

from targets import load


async def main():
    targets = await load()
    with open("targets.txt", "w", encoding="utf-8") as f:
        for t in targets:
            f.write(str(t["nr"]) + " | " + t["market"]["lang"] + " | " +
                    t["domain"] + " | " + t["desc"] + "\n")
    print("zapisano", len(targets))


asyncio.run(main())
