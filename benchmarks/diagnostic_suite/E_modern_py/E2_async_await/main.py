async def helper():
    return 1

async def worker():
    await helper()

worker()
