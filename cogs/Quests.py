import discord
from discord.ext import commands
from discord import app_commands
import json
import os
import random
from datetime import datetime

ECON_FILE = "moderation_data.json"

class Quests(commands.Cog):
    quest_group = app_commands.Group(name="quest", description="📜 Daily quests", guild_only=True)

    def __init__(self, bot):
        self.bot = bot

    def load_data(self):
        if os.path.exists(ECON_FILE):
            try:
                with open(ECON_FILE, "r") as f:
                    return json.load(f)
            except json.JSONDecodeError:
                return {}
        return {}

    def save_data(self, data):
        with open(ECON_FILE, "w") as f:
            json.dump(data, f, indent=4)

    def get_user(self, user_id):
        data = self.load_data()
        user_id = str(user_id)
        if user_id not in data:
            data[user_id] = {
                "cash": 500, "bank": 0, "xp": 0, "level": 1,
                "quest_type": None, "quest_target": 0, "quest_progress": 0,
                "quest_reward_cash": 0, "quest_reward_xp": 0,
                "quest_date": "", "quest_claimed": False
            }
            self.save_data(data)
        return data[user_id]

    def assign_daily_quest(self, user_data):
        today = datetime.now().strftime("%Y-%m-%d")
        if user_data.get("quest_date") != today:
            quest_types = [
                ("chat", "Send 15 messages in chat", 15, 1000, 150),
                ("gamble", "Win 3 games of Blackjack or Slots", 3, 1500, 200),
                ("bank", "Deposit cash into your bank vault", 1, 1200, 100)
            ]
            chosen = random.choice(quest_types)
            
            user_data["quest_date"] = today
            user_data["quest_type"] = chosen[0]
            user_data["quest_desc"] = chosen[1]
            user_data["quest_target"] = chosen[2]
            user_data["quest_progress"] = 0
            user_data["quest_reward_cash"] = chosen[3]
            user_data["quest_reward_xp"] = chosen[4]
            user_data["quest_claimed"] = False

    @quest_group.command(name="view", description="View your daily community quest and claim rewards")
    async def quest(self, interaction: discord.Interaction):
        data = self.load_data()
        uid = str(interaction.user.id)
        user_data = self.get_user(uid)

        self.assign_daily_quest(user_data)
        data[uid] = user_data
        self.save_data(data)

        desc = user_data.get("quest_desc", "Complete tasks to earn rewards!")
        target = user_data.get("quest_target", 1)
        progress = user_data.get("quest_progress", 0)
        c_reward = user_data.get("quest_reward_cash", 1000)
        xp_reward = user_data.get("quest_reward_xp", 100)
        claimed = user_data.get("quest_claimed", False)

        percent = min(int((progress / target) * 100), 100)
        bar = "█" * (percent // 10) + "░" * (10 - (percent // 10))

        embed = discord.Embed(
            title="📜 Daily Quest Board",
            description=f"**Objective:** {desc}\n\n"
                        f"📊 **Progress:** `{progress}/{target}`\n"
                        f"`[{bar}]` **{percent}%**\n\n"
                        f"🎁 **Rewards:** `$ {c_reward:,}` cash + `{xp_reward}` XP",
            color=discord.Color.teal()
        )

        if progress >= target and not claimed:
            embed.add_field(name="Status", value="✅ **Completed!** Run `/quest view claim` to get your loot.", inline=False)
        elif claimed:
            embed.add_field(name="Status", value="🏆 **Reward Claimed!** Check back tomorrow for a new quest.", inline=False)
        else:
            embed.add_field(name="Status", value="⏳ In Progress...", inline=False)

        await interaction.response.send_message(embed=embed, ephemeral=True)

    @quest_group.command(name="claim", description="Claim your completed daily quest rewards")
    async def claim_quest(self, interaction: discord.Interaction):
        data = self.load_data()
        uid = str(interaction.user.id)
        user_data = self.get_user(uid)

        self.assign_daily_quest(user_data)

        target = user_data.get("quest_target", 1)
        progress = user_data.get("quest_progress", 0)
        claimed = user_data.get("quest_claimed", False)

        if progress < target:
            await interaction.response.send_message("❌ You have not completed your daily quest objective yet!", ephemeral=True)
            return

        if claimed:
            await interaction.response.send_message("❌ You have already claimed this reward today!", ephemeral=True)
            return

        c_reward = user_data.get("quest_reward_cash", 1000)
        xp_reward = user_data.get("quest_reward_xp", 100)

        user_data["cash"] = user_data.get("cash", 500) + c_reward
        user_data["xp"] = user_data.get("xp", 0) + xp_reward
        user_data["quest_claimed"] = True

        data[uid] = user_data
        self.save_data(data)

        await interaction.response.send_message(
            f"🎉 **Quest Reward Claimed!**\n"
            f"• Added **$ {c_reward:,}** to your wallet.\n"
            f"• Added **{xp_reward} XP** to your profile.",
            ephemeral=True
        )

async def setup(bot):
    await bot.add_cog(Quests(bot))