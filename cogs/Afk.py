import discord
from discord.ext import commands
from discord import app_commands
import time

class AFK(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        # Dictionary to store user AFK states: {user_id: {"reason": str, "time": float}}
        self.afk_users = {}

    @app_commands.command(name="afk", description="💤 Set your AFK status with an optional reason")
    @app_commands.describe(reason="Why are you stepping away?")
    async def afk(self, interaction: discord.Interaction, reason: str = "AFK"):
        self.afk_users[interaction.user.id] = {
            "reason": reason,
            "time": time.time()
        }
        
        embed = discord.Embed(
            title="💤 [LUKE.exe // AFK PROTOCOL ENGAGED]",
            description=f"**{interaction.user.mention}** is now marked as AFK.\n📌 **Reason:** `{reason}`",
            color=discord.Color.green()
        )
        embed.set_footer(text="LUKE.exe System Manager • Status will auto-clear upon your return")
        await interaction.response.send_message(embed=embed)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return

        # 1. Check if the message author was AFK and has returned
        if message.author.id in self.afk_users:
            afk_data = self.afk_users.pop(message.author.id)
            duration = int(time.time() - afk_data["time"])
            
            # Format time duration nicely
            mins, secs = divmod(duration, 60)
            hours, mins = divmod(mins, 60)
            time_str = f"{hours}h {mins}m {secs}s" if hours > 0 else f"{mins}m {secs}s" if mins > 0 else f"{secs}s"

            return_embed = discord.Embed(
                description=f"⚡ **Welcome back, {message.author.mention}!** Your AFK status has been cleared. (Gone for `{time_str}`)",
                color=discord.Color.green()
            )
            try:
                await message.channel.send(embed=return_embed, delete_after=10)
            except Exception:
                pass

        # 2. Check if anyone mentioned or replied to an AFK user
        mentioned_users = message.mentions
        if message.reference and message.reference.resolved:
            if isinstance(message.reference.resolved, discord.Message):
                ref_author = message.reference.resolved.author
                if ref_author not in mentioned_users:
                    mentioned_users.append(ref_author)

        for user in mentioned_users:
            if user.id in self.afk_users:
                afk_info = self.afk_users[user.id]
                reason = afk_info["reason"]
                timestamp = int(afk_info["time"])

                alert_embed = discord.Embed(
                    description=f"💤 **{user.name} is currently AFK:** `{reason}` (<t:{timestamp}:R>)",
                    color=discord.Color.yellow()
                )
                try:
                    await message.channel.send(embed=alert_embed, delete_after=10)
                except Exception:
                    pass

async def setup(bot):
    await bot.add_cog(AFK(bot))