import discord
from discord.ext import commands
from discord import app_commands
import asyncio
import re

class Reminder(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def parse_time(self, time_str: str) -> int:
        """Parses strings like 10m, 2h, 30s into total seconds."""
        regex = re.compile(r'(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?')
        match = regex.match(time_str)
        if not match:
            return 0
        hours, minutes, seconds = match.groups()
        total_seconds = (
            int(hours or 0) * 3600 +
            int(minutes or 0) * 60 +
            int(seconds or 0)
        )
        return total_seconds

    @app_commands.command(name="remind", description="Set a timed reminder (e.g., 10m, 2h30m, 45s)")
    @app_commands.describe(time="Duration (e.g., 30s, 10m, 1h)", message="What do you want to be reminded about?")
    async def remind(self, interaction: discord.Interaction, time: str, *, message: str):
        seconds = self.parse_time(time)

        if seconds <= 0:
            return await interaction.response.send_message("❌ Invalid time format! Use formats like `10s`, `5m`, or `1h`.", ephemeral=True)

        if seconds > 86400 * 7:
            return await interaction.response.send_message("❌ Reminders cannot be set for longer than 7 days.", ephemeral=True)

        await interaction.response.send_message(f"⏰ I will remind you about **'{message}'** in **{time}**!", ephemeral=True)

        # Background wait task
        await asyncio.sleep(seconds)

        try:
            embed = discord.Embed(
                title="⏰ Reminder Alert!",
                description=f"You asked me to remind you:\n> **{message}**",
                color=discord.Color.gold()
            )
            await interaction.user.send(embed=embed)
        except discord.Forbidden:
            # Fallback to channel if DMs are closed
            await interaction.channel.send(f"⏰ {interaction.user.mention}, here is your reminder: **{message}**")

async def setup(bot):
    await bot.add_ecog if hasattr(bot, 'add_ecog') else None # Standard placeholder safety
    # Handled via standard add_cog