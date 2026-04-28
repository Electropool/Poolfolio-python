import discord
from discord.ext import commands

from database import db
from utils.logger import logger


class MessageEvents(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot:
            return
        if not message.guild:
            return

        guild_id = str(message.guild.id)
        config = await db.get_guild_config(guild_id)

        if not config or not config.get("portfolio_channel_id"):
            return
        if str(message.channel.id) != config["portfolio_channel_id"]:
            return

        # Inside portfolio channel:
        # Any message NOT from: bot, slash command interaction, whitelisted roles -> MUST be deleted instantly

        # Check whitelist roles
        whitelist_roles = await db.get_whitelist_roles(guild_id)
        member = message.author

        if isinstance(member, discord.Member):
            has_whitelisted = any(str(role.id) in whitelist_roles for role in member.roles)
            if has_whitelisted:
                return

        try:
            await message.delete()
            logger.info(f"Deleted unauthorized message from {message.author} in portfolio channel (guild: {guild_id})")

            try:
                dm_channel = await message.author.create_dm()
                await dm_channel.send(
                    f"❌ **Message Deleted**\n"
                    f"Your message in <#{config['portfolio_channel_id']}> was removed because that channel only allows portfolio submissions via `/portfolio` or from whitelisted roles."
                )
            except (discord.Forbidden, discord.HTTPException):
                pass

        except (discord.Forbidden, discord.NotFound) as e:
            logger.error(f"Failed to delete message in portfolio channel: {e}")


async def setup(bot: commands.Bot):
    await bot.add_cog(MessageEvents(bot))
