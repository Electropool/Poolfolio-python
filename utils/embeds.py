import discord
from typing import List, Optional

BRAND_COLOR = discord.Color(0x5865F2)
ERROR_COLOR = discord.Color(0xED4245)
SUCCESS_COLOR = discord.Color(0x57F287)
WARNING_COLOR = discord.Color(0xFEE75C)


def build_portfolio_embed(member: discord.Member, fields: list, data: dict) -> discord.Embed:
    embed = discord.Embed(
        title="📋 Portfolio",
        color=BRAND_COLOR,
        timestamp=discord.utils.utcnow(),
    )
    embed.set_author(
        name=member.display_name,
        icon_url=member.display_avatar.url,
    )
    embed.set_thumbnail(url=member.display_avatar.url)
    embed.set_footer(text="poolfolio • Portfolio System")

    for field in fields:
        value = data.get(field["field_key"])
        if value is not None and str(value).strip() != "":
            embed.add_field(name=field["label"], value=str(value), inline=True)

    return embed


def build_instruction_embed() -> discord.Embed:
    embed = discord.Embed(
        title="📝 Create Your Portfolio",
        description=(
            "**Welcome to the Portfolio Channel!**\n\n"
            "Use the `/portfolio` command to create or update your portfolio.\n\n"
            "> This channel is reserved for portfolio entries only.\n"
            "> All non-portfolio messages will be automatically removed."
        ),
        color=BRAND_COLOR,
        timestamp=discord.utils.utcnow(),
    )
    embed.set_footer(text="poolfolio • Portfolio System")
    return embed


def build_error_embed(message: str) -> discord.Embed:
    return discord.Embed(title="❌ Error", description=message, color=ERROR_COLOR, timestamp=discord.utils.utcnow())


def build_success_embed(message: str) -> discord.Embed:
    return discord.Embed(title="✅ Success", description=message, color=SUCCESS_COLOR, timestamp=discord.utils.utcnow())


def build_setup_embed(config: Optional[dict], fields: list, roles: list) -> discord.Embed:
    embed = discord.Embed(
        title="⚙️ poolfolio Setup",
        description="Configure your portfolio system below.",
        color=BRAND_COLOR,
        timestamp=discord.utils.utcnow(),
    )
    embed.set_footer(text="poolfolio • Setup Panel")

    channel_val = f"<#{config['portfolio_channel_id']}>" if config and config.get("portfolio_channel_id") else "`Not set`"
    embed.add_field(name="📌 Portfolio Channel", value=channel_val, inline=False)

    if fields:
        field_list = "\n".join(
            f"`{i+1}.` **{f['label']}** — `{f['field_type']}` {'*(required)*' if f['required'] else '*(optional)*'}"
            for i, f in enumerate(fields)
        )
    else:
        field_list = "`No fields configured`"

    embed.add_field(name="📋 Fields", value=field_list, inline=False)

    role_list = ", ".join(f"<@&{r}>" for r in roles) if roles else "`No whitelisted roles`"
    embed.add_field(name="🔒 Whitelisted Roles", value=role_list, inline=False)

    return embed
