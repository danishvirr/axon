
import asyncio
import logging
import traceback

import discord
import uvicorn

from reo.engine.Bot import AutoShardedBot
from reo.console.logging import logger
from reo.config.config import BotConfigClass


BotConfig = BotConfigClass()
bot = AutoShardedBot()


async def start_bot():
    try:
        logger.info("Starting Discord bot...")

        await bot.start(
            BotConfig.TOKEN,
            reconnect=True
        )

    except discord.LoginFailure as error:
        logger.error(f"Discord login failed: {error}")
        raise

    except discord.HTTPException as error:
        if error.status == 429:
            retry_after = error.response.headers.get(
                "Retry-After", "Unknown"
            )
            logger.error(
                f"Discord rate limited. Retry after: {retry_after}"
            )
        else:
            logger.error(
                f"Discord HTTP error: {error.status} - {error}"
            )
        raise

    except asyncio.CancelledError:
        logger.info("Bot task cancelled.")
        raise

    except Exception:
        logger.error(
            f"Bot startup error:\n{traceback.format_exc()}"
        )
        raise


async def start_web():
    try:
        class EndpointFilter(logging.Filter):
            def filter(self, record: logging.LogRecord) -> bool:
                return "/live" not in record.getMessage()

        logging.getLogger("uvicorn.access").addFilter(
            EndpointFilter()
        )

        web_config = uvicorn.Config(
            app=surface_server.app,
            host=BotConfig.WEB_HOST,
            port=BotConfig.WEB_PORT,
            log_level="info",
        )

        server = uvicorn.Server(web_config)

        logger.info(
            f"Starting dashboard on "
            f"{BotConfig.WEB_HOST}:{BotConfig.WEB_PORT}"
        )

        await server.serve()

    except asyncio.CancelledError:
        logger.info("Dashboard task cancelled.")
        raise

    except Exception:
        logger.error(
            f"Dashboard error:\n{traceback.format_exc()}"
        )
        raise


async def main():
    global surface_server

    try:
        from reo.workflows.bootstrap import prepare_runtime
        from reo.surface import server as surface_server
        from reo.style.sync_emojis import run_sync

        # Prepare runtime
        await prepare_runtime()

        # Bind Discord bot to dashboard
        surface_server.bind_bot(bot)

        logger.separator()

        # Emoji synchronization
        if BotConfig.SYNC_EMOJIS:
            logger.info("Starting emoji synchronization...")
            run_sync()
        else:
            logger.info(
                "Emoji synchronization is disabled via config."
            )

        logger.separator()

        # Load extensions
        await bot.load_extension("reo.src")

        tasks = []

        # Start dashboard
        if BotConfig.DASHBOARD_ENABLED:
            tasks.append(
                asyncio.create_task(
                    start_web(),
                    name="Dashboard"
                )
            )
        else:
            logger.info("Dashboard is disabled via config.")

        # Start Discord bot
        tasks.append(
            asyncio.create_task(
                start_bot(),
                name="Discord Bot"
            )
        )

        # Stop everything if either service exits
        done, pending = await asyncio.wait(
            tasks,
            return_when=asyncio.FIRST_COMPLETED
        )

        for task in done:
            await task

    except asyncio.CancelledError:
        logger.info("Application shutting down.")

    except Exception:
        logger.error(
            f"Application error:\n{traceback.format_exc()}"
        )

    finally:
        # Cancel remaining tasks
        for task in tasks if "tasks" in locals() else []:
            if not task.done():
                task.cancel()

        if "tasks" in locals() and tasks:
            await asyncio.gather(
                *tasks,
                return_exceptions=True
            )

        # Close Discord connection
        if not bot.is_closed():
            await bot.close()

        logger.info("Application stopped.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Application stopped by user.")
