import wavelink
import asyncio
import os

from reo.console.logging import logger



running = False
async def on_node(bot):
    global running
    while not bot.is_ready():
        # logger.info("Waiting for bot to be ready to connect to Lavalink")
        await asyncio.sleep(1)
    if running:
        await wavelink.Pool.reconnect()
        return logger.info("Reconnected to Lavalink nodes")
    running = True
    
    uri = os.getenv("LAVALINK_URI", "https://lava-v4.ajieblogs.eu.org:443/")
    password = os.getenv("LAVALINK_PASSWORD", "https://dsc.gg/ajidevserver")
    nodes = [wavelink.Node(uri=uri, password=password, retries=3)]
    try:
        await wavelink.Pool.connect(nodes=nodes, client=bot)
    except Exception as error:
        running = False
        return logger.error(f"Could not connect to Lavalink ({uri}): {error}. Music is unavailable; set LAVALINK_URI and LAVALINK_PASSWORD to a working node.")
    connected = [n for n in wavelink.Pool.nodes.values() if n.status == wavelink.NodeStatus.CONNECTED]
    if connected:
        logger.info(f"Connected to Lavalink with {len(connected)}/{len(nodes)} nodes")
    else:
        logger.error(f"No Lavalink node connected ({uri}). Music is unavailable; set LAVALINK_URI and LAVALINK_PASSWORD to a working node.")
