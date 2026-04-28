import discord
from discord import app_commands
from discord.ext import commands
from typing import List, Optional, Dict
import asyncio

from database import db
from utils.embeds import (
    build_portfolio_embed,
    build_instruction_embed,
    build_error_embed,
)
from utils.validation import validate_field_value, sanitize_value
from utils.logger import logger

FIELDS_PER_MODAL = 5


def build_modal(fields: list, chunk_index: int, total_chunks: int) -> discord.ui.Modal:
    class PortfolioModal(discord.ui.Modal, title=f"Portfolio — Page {chunk_index + 1}/{total_chunks}"):
        def __init__(self, fields_chunk, chunk_idx, total):
            super().__init__(timeout=300)
            self.fields_chunk = fields_chunk
            self.chunk_idx = chunk_idx
            self.total = total
            self.collected = {}
            self.error = None

            for field in fields_chunk:
                label_text = field["label"] + (" *" if field["required"] else " (optional)")
                placeholder = "Enter a number..." if field["field_type"] == "number" else f"Enter your {field['label'].lower()}..."
                text_input = discord.ui.TextInput(
                    label=label_text[:45],
                    custom_id=field["field_key"],
                    placeholder=placeholder,
                    required=bool(field["required"]),
                    max_length=500,
                )
                self.add_item(text_input)

        async def on_submit(self, interaction: discord.Interaction):
            for field in self.fields_chunk:
                raw_value = ""
                for child in self.children:
                    if child.custom_id == field["field_key"]:
                        raw_value = child.value or ""
                        break

                if field["required"] and not raw_value.strip():
                    self.error = f"**{field['label']}** is required and cannot be empty."
                    await interaction.response.send_message(
                        embed=build_error_embed(self.error), ephemeral=True
                    )
                    return

                if raw_value.strip():
                    valid, err_msg = validate_field_value(raw_value, field["field_type"], field["label"])
                    if not valid:
                        self.error = err_msg
                        await interaction.response.send_message(
                            embed=build_error_embed(self.error), ephemeral=True
                        )
                        return
                    self.collected[field["field_key"]] = sanitize_value(raw_value, field["field_type"])

            await interaction.response.defer()

    modal = PortfolioModal(fields, chunk_index, total_chunks)
    return modal


class PortfolioStartView(discord.ui.View):
    def __init__(self, user_id: int):
        super().__init__(timeout=300)
        self.user_id = user_id
        self.started = False
        self.cancelled = False

    @discord.ui.button(label="📝 Start Portfolio", style=discord.ButtonStyle.primary, custom_id="portfolio_start")
    async def start_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("This is not your portfolio form.", ephemeral=True)
            return
        self.started = True
        self.stop()
        await interaction.response.defer()

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary, custom_id="portfolio_cancel")
    async def cancel_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("This is not your portfolio form.", ephemeral=True)
            return
        self.cancelled = True
        self.stop()
        await interaction.response.edit_message(content="❌ Portfolio creation cancelled.", view=None)


class ContinueView(discord.ui.View):
    def __init__(self, user_id: int, chunk: int, total: int):
        super().__init__(timeout=300)
        self.user_id = user_id
        self.proceed = False
        self.cancelled = False

        self.continue_btn = discord.ui.Button(
            label=f"➡️ Continue ({chunk + 1}/{total})",
            style=discord.ButtonStyle.primary,
            custom_id=f"continue_{chunk}",
        )
        self.continue_btn.callback = self._on_continue
        self.add_item(self.continue_btn)

        cancel_btn = discord.ui.Button(label="Cancel", style=discord.ButtonStyle.secondary, custom_id="cancel")
        cancel_btn.callback = self._on_cancel
        self.add_item(cancel_btn)

    async def _on_continue(self, interaction: discord.Interaction):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("This is not your portfolio form.", ephemeral=True)
            return
        self.proceed = True
        self.stop()
        await interaction.response.defer()

    async def _on_cancel(self, interaction: discord.Interaction):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("This is not your portfolio form.", ephemeral=True)
            return
        self.cancelled = True
        self.stop()
        await interaction.response.edit_message(content="❌ Portfolio creation cancelled.", view=None)


class PortfolioCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="portfolio", description="Create or update your portfolio profile")
    async def portfolio(self, interaction: discord.Interaction):
        guild_id = str(interaction.guild_id)
        config = await db.get_guild_config(guild_id)

        if not config or not config.get("portfolio_channel_id"):
            return await interaction.response.send_message(
                embed=build_error_embed("The portfolio system has not been set up yet. An admin must run `/setup` first."),
                ephemeral=True,
            )

        fields = await db.get_fields(guild_id)
        if not fields:
            return await interaction.response.send_message(
                embed=build_error_embed("No portfolio fields have been configured. An admin must add fields via `/setup`."),
                ephemeral=True,
            )

        # Chunk fields
        chunks = [fields[i:i + FIELDS_PER_MODAL] for i in range(0, len(fields), FIELDS_PER_MODAL)]
        collected_data: Dict[str, str] = {}

        # Show start view
        start_view = PortfolioStartView(interaction.user.id)
        await interaction.response.send_message(
            content="### 📋 poolfolio — Portfolio Setup\nClick **Start Portfolio** to begin filling in your profile.",
            view=start_view,
            ephemeral=True,
        )

        await start_view.wait()

        if start_view.cancelled or not start_view.started:
            return

        # Process each chunk
        for i, chunk in enumerate(chunks):
            modal = build_modal(chunk, i, len(chunks))

            if i == 0:
                # We need to send the modal from the original interaction context
                # Re-fetch the reply message and trigger modal from a button press
                # Instead, use followup approach with a new button view
                trigger_view = _ModalTriggerView(interaction.user.id, modal, i, len(chunks))
                await interaction.edit_original_response(
                    content=f"✅ Ready! Click to fill in page {i+1}/{len(chunks)}.",
                    view=trigger_view,
                )
                await trigger_view.wait()
            else:
                continue_view = ContinueView(interaction.user.id, i, len(chunks))
                await interaction.edit_original_response(
                    content=f"✅ Page {i}/{len(chunks)} complete! Click **Continue** for the next section.",
                    view=continue_view,
                )
                await continue_view.wait()

                if continue_view.cancelled:
                    return

                trigger_view = _ModalTriggerView(interaction.user.id, modal, i, len(chunks))
                await interaction.edit_original_response(
                    content=f"Click to fill in page {i+1}/{len(chunks)}.",
                    view=trigger_view,
                )
                await trigger_view.wait()

            if trigger_view.cancelled:
                return
            if trigger_view.timed_out:
                await interaction.edit_original_response(
                    content="⏰ Portfolio creation timed out. Please run `/portfolio` again.", view=None
                )
                return
            if trigger_view.error:
                return  # Error already sent to user

            collected_data.update(trigger_view.modal_data)

        # Finalize
        await interaction.edit_original_response(content="⏳ Publishing your portfolio...", view=None)
        await self._finalize_portfolio(interaction, guild_id, config, fields, collected_data)

    async def _finalize_portfolio(
        self,
        interaction: discord.Interaction,
        guild_id: str,
        config: dict,
        fields: list,
        data: dict,
    ):
        try:
            channel = self.bot.get_channel(int(config["portfolio_channel_id"]))
            if not channel:
                channel = await self.bot.fetch_channel(int(config["portfolio_channel_id"]))

            if not channel:
                return await interaction.edit_original_response(
                    content="❌ Portfolio channel not found. Please ask an admin to reconfigure."
                )

            member = interaction.guild.get_member(interaction.user.id) or interaction.user
            embed = build_portfolio_embed(member, fields, data)

            # Delete old instruction message
            if config.get("instruction_message_id"):
                try:
                    old_instr = await channel.fetch_message(int(config["instruction_message_id"]))
                    await old_instr.delete()
                except Exception:
                    pass

            # Delete old portfolio
            existing = await db.get_portfolio(guild_id, str(interaction.user.id))
            if existing and existing.get("message_id"):
                try:
                    old_portfolio = await channel.fetch_message(int(existing["message_id"]))
                    await old_portfolio.delete()
                except Exception:
                    pass

            # Send new portfolio
            portfolio_msg = await channel.send(
                content=f"<@{interaction.user.id}>",
                embed=embed,
            )

            await db.save_portfolio(guild_id, str(interaction.user.id), str(portfolio_msg.id), data)

            # Send instruction message
            instr_msg = await channel.send(embed=build_instruction_embed())
            await db.set_instruction_message_id(guild_id, str(instr_msg.id))

            await interaction.edit_original_response(content="✅ Your portfolio has been published!")
            logger.info(f"Portfolio submitted by {interaction.user} in guild {guild_id}")

        except Exception as e:
            logger.error(f"Error finalizing portfolio: {e}")
            await interaction.edit_original_response(
                content="❌ An error occurred while publishing your portfolio. Please try again."
            )


class _ModalTriggerView(discord.ui.View):
    """A view with a single button that opens a modal."""

    def __init__(self, user_id: int, modal: discord.ui.Modal, chunk_idx: int, total: int):
        super().__init__(timeout=300)
        self.user_id = user_id
        self.modal = modal
        self.modal_data: Dict[str, str] = {}
        self.cancelled = False
        self.timed_out = False
        self.error = False

        open_btn = discord.ui.Button(
            label=f"📝 Fill in Page {chunk_idx + 1}/{total}",
            style=discord.ButtonStyle.primary,
        )
        open_btn.callback = self._open_modal
        self.add_item(open_btn)

        cancel_btn = discord.ui.Button(label="Cancel", style=discord.ButtonStyle.secondary)
        cancel_btn.callback = self._cancel
        self.add_item(cancel_btn)

    async def _open_modal(self, interaction: discord.Interaction):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("This is not your form.", ephemeral=True)
            return
        await interaction.response.send_modal(self.modal)
        # Wait for modal to complete
        await self.modal.wait()
        if self.modal.error:
            self.error = True
        else:
            self.modal_data = self.modal.collected
        self.stop()

    async def _cancel(self, interaction: discord.Interaction):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("This is not your form.", ephemeral=True)
            return
        self.cancelled = True
        self.stop()
        await interaction.response.edit_message(content="❌ Portfolio creation cancelled.", view=None)

    async def on_timeout(self):
        self.timed_out = True


async def setup(bot: commands.Bot):
    await bot.add_cog(PortfolioCog(bot))
