import discord
from discord import app_commands
from discord.ext import commands
import time
import os
import json

ECON_FILE = "moderation_data.json"

class Daily(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def load_data(self):
        if os.path.exists(ECON_FILE):
            try:
                with open(ECON_FILE, "r") as f:
                    return json.load(f)
            except:
                return {}
        return {}

    def save_data(self, data):
        with open(ECON_FILE, "w") as f:
            json.dump(data, f, indent=4)

    @app_commands.command(name="daily", description="🎁 Claim your daily credit payout.")
    async def daily(self, interaction: discord.Interaction):
        user_id = str(interaction.user.id)
        current_time = int(time.time())
        cooldown = 86400  # 24 hours in seconds

        data = self.load_data()

        if user_id not in data:
            data[user_id] = {
                "cash": 500, "bank": 0, 
                "bj_wins": 0, "bj_losses": 0, "bj_pushes": 0, "bj_profit": 0,
                "inventory": "", "last_daily": 0
            }

        # Ensure last_daily key exists if user was created from another command
        if "last_daily" not in data[user_id]:
            data[user_id]["last_daily"] = 0

        last_daily = data[user_id]["last_daily"]
        time_elapsed = current_time - last_daily

        if time_elapsed < cooldown:
            time_left = cooldown - time_elapsed
            hours = time_left // 3600
            minutes = (time_left % 3600) // 60
            return await interaction.response.send_message(
                f"`[LUKE.exe // ERROR]`: Cooldown active. You can claim your next daily reward in **{hours}h {minutes}m**.", 
                ephemeral=True
            )

        reward = 1000
        data[user_id]["cash"] += reward
        data[user_id]["last_daily"] = current_time
        self.save_data(data)

        new_balance = data[user_id]["cash"]

        embed = discord.Embed(
            title="🎁 DAILY REWARD CLAIMED!",
            description=f"✅ Successfully collected your daily payout of **$ {reward:,}** credits!\n💳 New Wallet Balance: **$ {new_balance:,}**",
            color=discord.Color.green()
        )
        embed.set_footer(text="LUKE.exe // Daily secure sync complete.")
        await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(Daily(bot))