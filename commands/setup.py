import discord
from discord import app_commands
from discord.ext import commands
import re

from database import db
from utils.embeds import build_setup_embed, build_error_embed, build_instruction_embed
from utils.logger import logger


def is_admin():
    async def predicate(interaction: discord.Interaction) -> bool:
        if not interaction.user.guild_permissions.manage_guild:
            await interaction.response.send_message(
                embed=build_error_embed("You need the **Manage Server** permission to use this command."),
                ephemeral=True,
            )
            return False
        return True
    return app_commands.check(predicate)


class SetupMainView(discord.ui.View):
    def __init__(self, cog: "SetupCog", interaction: discord.Interaction, fields: list):
        super().__init__(timeout=300)
        self.cog = cog
        self.root_interaction = interaction
        self.has_fields = len(fields) > 0

        self.clear_fields_btn.disabled = not self.has_fields
        self.remove_field_btn.disabled = not self.has_fields

    @discord.ui.button(label="📌 Set Channel", style=discord.ButtonStyle.primary, row=0)
    async def set_channel_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.root_interaction.user.id:
            return await interaction.response.send_message("Not your panel.", ephemeral=True)
        self.stop()
        await self.cog.handle_set_channel(interaction, self.root_interaction)

    @discord.ui.button(label="➕ Add Field", style=discord.ButtonStyle.success, row=0)
    async def add_field_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.root_interaction.user.id:
            return await interaction.response.send_message("Not your panel.", ephemeral=True)
        self.stop()
        await self.cog.handle_add_field(interaction, self.root_interaction)

    @discord.ui.button(label="🗑️ Remove Field", style=discord.ButtonStyle.danger, row=0)
    async def remove_field_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.root_interaction.user.id:
            return await interaction.response.send_message("Not your panel.", ephemeral=True)
        self.stop()
        await self.cog.handle_remove_field(interaction, self.root_interaction)

    @discord.ui.button(label="🔒 Whitelist Roles", style=discord.ButtonStyle.secondary, row=1)
    async def roles_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.root_interaction.user.id:
            return await interaction.response.send_message("Not your panel.", ephemeral=True)
        self.stop()
        await self.cog.handle_roles(interaction, self.root_interaction)

    @discord.ui.button(label="🔄 Clear All Fields", style=discord.ButtonStyle.danger, row=1)
    async def clear_fields_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.root_interaction.user.id:
            return await interaction.response.send_message("Not your panel.", ephemeral=True)
        self.stop()
        await self.cog.handle_clear_fields(interaction, self.root_interaction)


class AddFieldModal(discord.ui.Modal, title="Add Portfolio Field"):
    field_label = discord.ui.TextInput(
        label="Field Label (e.g. Name, Age, Country)",
        max_length=50,
        required=True,
    )
    field_type = discord.ui.TextInput(
        label='Field Type: "text" or "number"',
        placeholder="text",
        max_length=10,
        required=True,
    )
    field_required = discord.ui.TextInput(
        label='Required? "yes" or "no"',
        placeholder="yes",
        max_length=3,
        required=True,
    )

    def __init__(self):
        super().__init__(timeout=120)
        self.submitted_label = None
        self.submitted_type = None
        self.submitted_required = None

    async def on_submit(self, interaction: discord.Interaction):
        self.submitted_label = self.field_label.value.strip()
        self.submitted_type = self.field_type.value.strip().lower()
        self.submitted_required = self.field_required.value.strip().lower()
        await interaction.response.defer()


class ChannelSelectView(discord.ui.View):
    def __init__(self, user_id: int):
        super().__init__(timeout=60)
        self.user_id = user_id
        self.selected_channel_id = None

    @discord.ui.select(
        cls=discord.ui.ChannelSelect,
        placeholder="Select the portfolio channel",
        channel_types=[discord.ChannelType.text],
    )
    async def channel_select(self, interaction: discord.Interaction, select: discord.ui.ChannelSelect):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Not your panel.", ephemeral=True)
        self.selected_channel_id = str(select.values[0].id)
        self.stop()
        await interaction.response.defer()


class RoleSelectView(discord.ui.View):
    def __init__(self, user_id: int):
        super().__init__(timeout=60)
        self.user_id = user_id
        self.selected_roles = []
        self.cleared = False

    @discord.ui.select(
        cls=discord.ui.RoleSelect,
        placeholder="Select roles to whitelist",
        min_values=1,
        max_values=10,
    )
    async def role_select(self, interaction: discord.Interaction, select: discord.ui.RoleSelect):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Not your panel.", ephemeral=True)
        self.selected_roles = [str(r.id) for r in select.values]
        self.stop()
        await interaction.response.defer()

    @discord.ui.button(label="🗑️ Clear All Whitelisted Roles", style=discord.ButtonStyle.danger, row=1)
    async def clear_roles_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            return await interaction.response.send_message("Not your panel.", ephemeral=True)
        self.cleared = True
        self.stop()
        await interaction.response.defer()


class SetupCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="setup", description="Configure the poolfolio portfolio system")
    @app_commands.default_permissions(manage_guild=True)
    async def setup(self, interaction: discord.Interaction):
        if not interaction.user.guild_permissions.manage_guild:
            return await interaction.response.send_message(
                embed=build_error_embed("You need the **Manage Server** permission to use this command."),
                ephemeral=True,
            )
        await self.show_setup_panel(interaction, is_first=True)

    async def show_setup_panel(self, interaction: discord.Interaction, is_first: bool = False):
        guild_id = str(interaction.guild_id)
        config = await db.get_guild_config(guild_id)
        fields = await db.get_fields(guild_id)
        roles = await db.get_whitelist_roles(guild_id)

        embed = build_setup_embed(config, fields, roles)
        view = SetupMainView(self, interaction, fields)

        if is_first:
            await interaction.response.send_message(embed=embed, view=view, ephemeral=True)
        else:
            await interaction.edit_original_response(embed=embed, view=view)

    async def handle_set_channel(self, btn_interaction: discord.Interaction, root_interaction: discord.Interaction):
        channel_view = ChannelSelectView(root_interaction.user.id)
        await btn_interaction.response.edit_message(
            content="**Select the channel to use as the portfolio channel:**",
            embed=None,
            view=channel_view,
        )
        await channel_view.wait()

        if not channel_view.selected_channel_id:
            return await self.show_setup_panel(root_interaction)

        channel_id = channel_view.selected_channel_id
        guild_id = str(root_interaction.guild_id)
        await db.set_guild_config(guild_id, channel_id)

        try:
            channel = self.bot.get_channel(int(channel_id)) or await self.bot.fetch_channel(int(channel_id))
            config = await db.get_guild_config(guild_id)
            if config and config.get("instruction_message_id"):
                try:
                    old_msg = await channel.fetch_message(int(config["instruction_message_id"]))
                    await old_msg.delete()
                except Exception:
                    pass
            instr_msg = await channel.send(embed=build_instruction_embed())
            await db.set_instruction_message_id(guild_id, str(instr_msg.id))
        except Exception as e:
            logger.warning(f"Could not post instruction message: {e}")

        await root_interaction.edit_original_response(
            content=f"✅ Portfolio channel set to <#{channel_id}>",
            embed=None,
            view=None,
        )
        import asyncio
        await asyncio.sleep(1.5)
        await self.show_setup_panel(root_interaction)

    async def handle_add_field(self, btn_interaction: discord.Interaction, root_interaction: discord.Interaction):
        modal = AddFieldModal()
        await btn_interaction.response.send_modal(modal)
        await modal.wait()

        if not modal.submitted_label:
            return await self.show_setup_panel(root_interaction)

        label = modal.submitted_label
        raw_type = modal.submitted_type
        raw_required = modal.submitted_required

        field_type = raw_type if raw_type in ("text", "number") else "text"
        required = raw_required in ("yes", "y", "true")
        field_key = re.sub(r"[^a-z0-9]", "_", label.lower())[:50]

        existing_fields = await db.get_fields(str(root_interaction.guild_id))
        order = max((f["field_order"] for f in existing_fields), default=-1) + 1

        await db.add_field(str(root_interaction.guild_id), label, field_key, required, field_type, order)

        await root_interaction.edit_original_response(
            content=f"✅ Field **{label}** added (type: `{field_type}`, {'required' if required else 'optional'})",
            embed=None,
            view=None,
        )
        import asyncio
        await asyncio.sleep(1.5)
        await self.show_setup_panel(root_interaction)
        logger.info(f"Field '{label}' added for guild {root_interaction.guild_id}")

    async def handle_remove_field(self, btn_interaction: discord.Interaction, root_interaction: discord.Interaction):
        guild_id = str(root_interaction.guild_id)
        fields = await db.get_fields(guild_id)

        if not fields:
            await btn_interaction.response.edit_message(content="No fields to remove.", embed=None, view=None)
            import asyncio
            await asyncio.sleep(1.5)
            return await self.show_setup_panel(root_interaction)

        options = [
            discord.SelectOption(
                label=f["label"][:100],
                value=f["field_key"],
                description=f"Type: {f['field_type']} | {'Required' if f['required'] else 'Optional'}",
            )
            for f in fields[:25]
        ]

        class RemoveFieldView(discord.ui.View):
            def __init__(self, user_id):
                super().__init__(timeout=60)
                self.user_id = user_id
                self.selected_key = None

            @discord.ui.select(placeholder="Select a field to remove", options=options)
            async def field_select(self, interaction: discord.Interaction, select: discord.ui.Select):
                if interaction.user.id != self.user_id:
                    return await interaction.response.send_message("Not your panel.", ephemeral=True)
                self.selected_key = select.values[0]
                self.stop()
                await interaction.response.defer()

        remove_view = RemoveFieldView(root_interaction.user.id)
        await btn_interaction.response.edit_message(
            content="**Select the field you want to remove:**",
            embed=None,
            view=remove_view,
        )
        await remove_view.wait()

        if remove_view.selected_key:
            field = next((f for f in fields if f["field_key"] == remove_view.selected_key), None)
            await db.remove_field(guild_id, remove_view.selected_key)
            await root_interaction.edit_original_response(
                content=f"🗑️ Field **{field['label'] if field else remove_view.selected_key}** removed.",
                embed=None,
                view=None,
            )
            import asyncio
            await asyncio.sleep(1.5)

        await self.show_setup_panel(root_interaction)

    async def handle_roles(self, btn_interaction: discord.Interaction, root_interaction: discord.Interaction):
        role_view = RoleSelectView(root_interaction.user.id)
        await btn_interaction.response.edit_message(
            content=(
                "**Select roles to whitelist** (they can post in the portfolio channel without deletion):\n\n"
                "Or clear all existing whitelisted roles."
            ),
            embed=None,
            view=role_view,
        )
        await role_view.wait()

        guild_id = str(root_interaction.guild_id)

        if role_view.cleared:
            await db.clear_whitelist_roles(guild_id)
            await root_interaction.edit_original_response(
                content="🗑️ All whitelisted roles cleared.", embed=None, view=None
            )
        elif role_view.selected_roles:
            await db.clear_whitelist_roles(guild_id)
            for role_id in role_view.selected_roles:
                await db.add_whitelist_role(guild_id, role_id)
            role_mentions = ", ".join(f"<@&{r}>" for r in role_view.selected_roles)
            await root_interaction.edit_original_response(
                content=f"✅ Whitelisted roles updated: {role_mentions}", embed=None, view=None
            )

        import asyncio
        await asyncio.sleep(1.5)
        await self.show_setup_panel(root_interaction)

    async def handle_clear_fields(self, btn_interaction: discord.Interaction, root_interaction: discord.Interaction):
        await db.clear_fields(str(root_interaction.guild_id))
        await btn_interaction.response.edit_message(
            content="🔄 All portfolio fields cleared.", embed=None, view=None
        )
        import asyncio
        await asyncio.sleep(1.5)
        await self.show_setup_panel(root_interaction)


async def setup(bot: commands.Bot):
    await bot.add_cog(SetupCog(bot))
