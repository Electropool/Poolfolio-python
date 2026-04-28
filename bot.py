import asyncio
import os
import sys
from pathlib import Path

import discord
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from database.db import init_db
from utils.logger import logger

# Validate env
REQUIRED_ENV = ["BOT_TOKEN", "CLIENT_ID"]
for key in REQUIRED_ENV:
    if not os.getenv(key):
        logger.error(f"Missing required environment variable: {key}")
        sys.exit(1)

BOT_TOKEN = os.getenv("BOT_TOKEN")
GUILD_ID = os.getenv("GUILD_ID")


class poolfolio(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.guilds = True
        intents.guild_messages = True
        intents.members = True

        super().__init__(
            command_prefix="!",
            intents=intents,
            help_command=None,
        )

    async def setup_hook(self):
        # Initialize database
        await init_db()

        # Load cogs
        cogs = [
            "commands.portfolio",
            "commands.setup",
            "events.message_events",
        ]
        for cog in cogs:
            try:
                await self.load_extension(cog)
                logger.info(f"Loaded cog: {cog}")
            except Exception as e:
                logger.error(f"Failed to load cog {cog}: {e}")
                raise

        # Sync commands
        if GUILD_ID:
            guild = discord.Object(id=int(GUILD_ID))
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
            logger.info(f"Synced commands to guild: {GUILD_ID}")
        else:
            await self.tree.sync()
            logger.info("Synced commands globally (may take up to 1 hour)")

    async def on_ready(self):
        logger.info(f"poolfolio is online! Logged in as {self.user} (ID: {self.user.id})")
        await self.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name="/portfolio | poolfolio",
            ),
            status=discord.Status.online,
        )

    async def on_app_command_error(self, interaction: discord.Interaction, error: discord.app_commands.AppCommandError):
        logger.error(f"App command error in /{interaction.command.name if interaction.command else 'unknown'}: {error}")
        msg = "An unexpected error occurred while processing your command."
        try:
            if interaction.response.is_done():
                await interaction.followup.send(
                    embed=discord.Embed(title="❌ Error", description=msg, color=discord.Color(0xED4245)),
                    ephemeral=True,
                )
            else:
                await interaction.response.send_message(
                    embed=discord.Embed(title="❌ Error", description=msg, color=discord.Color(0xED4245)),
                    ephemeral=True,
                )
        except Exception:
            pass


async def main():
    bot = poolfolio()
    async with bot:
        await bot.start(BOT_TOKEN)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot shutting down.")
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)
