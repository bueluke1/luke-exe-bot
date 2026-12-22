import discord
from discord.ext import commands
from discord import app_commands
import json
import os
from datetime import datetime, timedelta

ECON_FILE = "moderation_data.json"

class Reputation(commands.Cog):
    rep_group = app_commands.Group(name="rep", description="⭐ Reputation", guild_only=True)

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
                "cash": 500,
                "bank": 0,
                "bj_wins": 0,
                "bj_losses": 0,
                "bj_pushes": 0,
                "bj_profit": 0,
                "inventory": "",
                "last_daily": 0,
                "xp": 0,
                "level": 1,
                "rep": 0,
                "last_rep_given": 0,
                "background": "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?q=80&w=1000&auto=format&fit=crop",
                "bar_color": "#5865F2",
                "text_color": "white"
            }
            self.save_data(data)
        
        user_data = data[user_id]
        defaults = {
            "cash": 500, "bank": 0, "bj_wins": 0, "bj_losses": 0, 
            "bj_pushes": 0, "bj_profit": 0, "inventory": "", "last_daily": 0,
            "xp": 0, "level": 1, "rep": 0, "last_rep_given": 0,
            "background": "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?q=80&w=1000&auto=format&fit=crop",
            "bar_color": "#5865F2", "text_color": "white"
        }
        updated = False
        for k, v in defaults.items():
            if k not in user_data:
                user_data[k] = v
                updated = True

        if updated:
            self.save_data(data)
            
        return user_data

    @rep_group.command(name="give", description="Give a reputation point to another user (24h cooldown)")
    @app_commands.describe(member="The user you want to give reputation to")
    async def rep(self, interaction: discord.Interaction, member: discord.Member):
        if member.id == interaction.user.id:
            await interaction.response.send_message("❌ You cannot give reputation to yourself!", ephemeral=True)
            return

        if member.bot:
            await interaction.response.send_message("❌ You cannot give reputation to bots!", ephemeral=True)
            return

        author_data = self.get_user(interaction.user.id)
        now = datetime.now().timestamp()
        last_rep = author_data.get("last_rep_given", 0)

        # 24-hour cooldown check (86400 seconds)
        cooldown = 86400
        if now - last_rep < cooldown:
            remaining = int(cooldown - (now - last_rep))
            hours = remaining // 3600
            minutes = (remaining % 3600) // 60
            await interaction.response.send_message(
                f"⏱️ You are on cooldown! You can give another reputation point in **{hours}h {minutes}m**.",
                ephemeral=True
            )
            return

        # Update target user's rep
        target_data = self.get_user(member.id)
        target_data["rep"] = target_data.get("rep", 0) + 1

        # Update author's last rep timestamp
        author_data["last_rep_given"] = now

        data = self.load_data()
        data[str(interaction.user.id)] = author_data
        data[str(member.id)] = target_data
        self.save_data(data)

        await interaction.response.send_message(
            f"🌟 **{interaction.user.mention}** gave a reputation point to **{member.mention}**!\n"
            f"• {member.display_name}'s Total Rep: **{target_data['rep']} ⭐**"
        )

    @rep_group.command(name="top", description="View the server's top reputation leaderboard")
    async def toprep(self, interaction: discord.Interaction):
        data = self.load_data()
        user_entries = [(uid, udata) for uid, udata in data.items() if not uid.startswith("_") and isinstance(udata, dict)]
        
        if not user_entries:
            await interaction.response.send_message("No reputation data recorded yet!", ephemeral=True)
            return

        sorted_users = sorted(
            user_entries,
            key=lambda item: item[1].get("rep", 0),
            reverse=True
        )[:10]

        embed = discord.Embed(title=f"🌟 Reputation Leaderboard — {interaction.guild.name}", color=discord.Color.purple())
        description = ""
        for rank_idx, (uid, udata) in enumerate(sorted_users, start=1):
            user = interaction.guild.get_member(int(uid))
            name = user.name if user else f"User ID: {uid}"
            rep_pts = udata.get("rep", 0)
            medal = "🥇" if rank_idx == 1 else "🥈" if rank_idx == 2 else "🥉" if rank_idx == 3 else f"`#{rank_idx}`"
            description += f"{medal} **{name}** — **{rep_pts}** Rep ⭐\n"

        embed.description = description if description.strip() else "No reputation points given out yet."
        await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(Reputation(bot))