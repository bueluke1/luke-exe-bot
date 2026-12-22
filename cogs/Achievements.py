import discord
from discord.ext import commands
from discord import app_commands
import json
import os

ECON_FILE = "moderation_data.json"

# Definition of all available server achievements
ACHIEVEMENTS = {
    "first_steps": {"name": "🌱 First Steps", "desc": "Reach Level 5", "reward": 1000},
    "elite_grinder": {"name": "⚡ Elite Grinder", "desc": "Reach Level 25", "reward": 10000},
    "high_roller": {"name": "💎 High Roller", "desc": "Win 10 Blackjack games", "reward": 5000},
    "crypto_whale": {"name": "🪙 Crypto Whale", "desc": "Own crypto holdings or portfolio value over $10,000", "reward": 7500},
    "social_butterfly": {"name": "💬 Social Butterfly", "desc": "Send 500 tracked messages in the server", "reward": 2500},
    "crime_boss": {"name": "🥷 Crime Boss", "desc": "Successfully commit 20 criminal hustles", "reward": 4000}
}

class Achievements(commands.Cog):
    achievements_group = app_commands.Group(name="achievements", description="🏅 Achievements", guild_only=True)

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

    def get_user_achievements(self, user_id):
        data = self.load_data()
        user_id = str(user_id)
        if user_id not in data:
            data[user_id] = {}
        if "achievements" not in data[user_id]:
            data[user_id]["achievements"] = []
        if "claimed_achievements" not in data[user_id]:
            data[user_id]["claimed_achievements"] = []
        self.save_data(data)
        return data[user_id]["achievements"], data[user_id]["claimed_achievements"]

    @achievements_group.command(name="view", description="View your unlocked badges and milestone trophies")
    async def achievements(self, interaction: discord.Interaction, member: discord.Member = None):
        target = member or interaction.user
        data = self.load_data()
        uid = str(target.id)
        
        user_data = data.get(uid, {})
        unlocked = user_data.get("achievements", [])
        
        embed = discord.Embed(title=f"🏆 Achievement Trophies — {target.display_name}", color=discord.Color.blue())
        
        desc = ""
        for key, info in ACHIEVEMENTS.items():
            status = "✅ **Unlocked**" if key in unlocked else "🔒 *Locked*"
            desc += f"### {info['name']}\n> {info['desc']}\n> **Reward:** `$ {info['reward']:,}` credits | **Status:** {status}\n\n"
            
        embed.description = desc
        embed.set_footer(text="Use /achievements view claim to collect your cash rewards for completed badges!")
        await interaction.response.send_message(embed=embed)

    @achievements_group.command(name="claim", description="Claim cash rewards for any unlocked achievements")
    async def claim_achievements(self, interaction: discord.Interaction):
        data = self.load_data()
        uid = str(interaction.user.id)
        
        if uid not in data:
            await interaction.response.send_message("❌ You don't have any progress data recorded yet!", ephemeral=True)
            return
            
        user_data = data[uid]
        unlocked = user_data.get("achievements", [])
        claimed = user_data.get("claimed_achievements", [])
        
        reward_total = 0
        newly_claimed = 0
        
        for key in unlocked:
            if key not in claimed:
                reward_total += ACHIEVEMENTS[key]["reward"]
                claimed.append(key)
                newly_claimed += 1
                
        if newly_claimed == 0:
            await interaction.response.send_message("❌ You have no unclaimed achievement rewards available right now!", ephemeral=True)
            return
            
        user_data["cash"] = user_data.get("cash", 0) + reward_total
        user_data["claimed_achievements"] = claimed
        data[uid] = user_data
        self.save_data(data)
        
        embed = discord.Embed(
            title="🎁 Achievements Claimed!",
            description=f"Successfully claimed rewards for **{newly_claimed}** new achievement(s)!\n💰 **Total Payout:** `$ {reward_total:,}` added to your wallet.",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(Achievements(bot))