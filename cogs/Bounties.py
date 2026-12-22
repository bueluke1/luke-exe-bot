import discord
from discord.ext import commands
from discord import app_commands
import json
import os
import random

ECON_FILE = "moderation_data.json"

class Bounties(commands.Cog):
    bounty_group = app_commands.Group(name="bounty", description="🎯 Hitman bounties", guild_only=True)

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

    def get_settings(self):
        data = self.load_data()
        if "_bounties" not in data:
            data["_bounties"] = {}  # Format: {target_id: {"amount": int, "poster": poster_id}}
            self.save_data(data)
        return data["_bounties"]

    @bounty_group.command(name="list", description="View active hitman bounties currently on the board")
    async def bounties_list(self, interaction: discord.Interaction):
        bounties = self.get_settings()
        
        if not bounties:
            embed = discord.Embed(title="📋 Active Hitman Bounties", description="*The streets are quiet. There are currently no active bounties.*", color=discord.Color.dark_embed())
            await interaction.response.send_message(embed=embed)
            return

        embed = discord.Embed(title="📋 Active Hitman Bounties", description="Use `/bounty collect` to hunt down a target and claim the pool!", color=discord.Color.red())
        
        desc = ""
        for target_id, info in bounties.items():
            target_user = interaction.guild.get_member(int(target_id))
            target_name = target_user.mention if target_user else f"Unknown User (`{target_id}`)"
            desc += f"👤 **Target:** {target_name}\n💰 **Bounty:** `$ {info['amount']:,}` credits\n---.----\n"
            
        embed.description = desc
        await interaction.response.send_message(embed=embed)

    @bounty_group.command(name="set", description="Place a cash bounty on another member's head")
    @app_commands.describe(member="The user to put a bounty on", amount="Cash amount to offer as reward")
    async def bounty_set(self, interaction: discord.Interaction, member: discord.Member, amount: int):
        if member.id == interaction.user.id:
            await interaction.response.send_message("❌ You cannot place a bounty on yourself!", ephemeral=True)
            return
        if member.bot:
            await interaction.response.send_message("❌ You cannot target bots.", ephemeral=True)
            return
        if amount < 500:
            await interaction.response.send_message("❌ The minimum bounty amount is `$500` credits.", ephemeral=True)
            return

        data = self.load_data()
        poster_id = str(interaction.user.id)
        
        if poster_id not in data or data[poster_id].get("cash", 0) < amount:
            await interaction.response.send_message("❌ You do not have enough cash in your wallet to fund this bounty!", ephemeral=True)
            return

        # Deduct cash from poster
        data[poster_id]["cash"] -= amount
        
        # Save bounty
        bounties = self.get_settings()
        target_str = str(member.id)
        
        if target_str in bounties:
            bounties[target_str]["amount"] += amount  # Stack onto existing bounty
        else:
            bounties[target_str] = {"amount": amount, "poster": interaction.user.id}
            
        data["_bounties"] = bounties
        self.save_data(data)

        embed = discord.Embed(
            title="🎯 Target Acquired — Bounty Posted",
            description=f"A contract has officially been placed on {member.mention}!\n💵 **Bounty Pool:** `$ {amount:,}` credits added.\n*Watch your back.*",
            color=discord.Color.dark_red()
        )
        await interaction.response.send_message(embed=embed)

    @bounty_group.command(name="collect", description="Attempt to hunt down a target and claim their bounty reward")
    @app_commands.describe(member="The target user you are hunting")
    async def collect_bounty(self, interaction: discord.Interaction, member: discord.Member):
        bounties = self.get_settings()
        target_str = str(member.id)
        
        if target_str not in bounties:
            await interaction.response.send_message(f"❌ {member.display_name} does not have an active bounty on their head!", ephemeral=True)
            return
            
        if member.id == interaction.user.id:
            await interaction.response.send_message("❌ You can't hunt yourself down!", ephemeral=True)
            return

        reward = bounties[target_str]["amount"]
        
        # 45% success rate for hunting a bounty
        success = random.random() < 0.45
        data = self.load_data()
        hunter_id = str(interaction.user.id)
        
        if hunter_id not in data:
            data[hunter_id] = {"cash": 500, "bank": 0}

        if success:
            # Remove bounty
            del bounties[target_str]
            data["_bounties"] = bounties
            
            # Pay hunter
            data[hunter_id]["cash"] = data[hunter_id].get("cash", 0) + reward
            self.save_data(data)
            
            embed = discord.Embed(
                title="🎯 Successful Hunt!",
                description=f"💥 You tracked down and eliminated {member.mention}!\n💰 **Reward Collected:** `$ {reward:,}` credits deposited into your wallet.",
                color=discord.Color.green()
            )
            await interaction.response.send_message(embed=embed)
        else:
            # Failed penalty (lose 10% of reward or $250 minimum)
            penalty = max(250, int(reward * 0.10))
            current_cash = data[hunter_id].get("cash", 0)
            penalty = min(current_cash, penalty)
            
            data[hunter_id]["cash"] -= penalty
            self.save_data(data)
            
            embed = discord.Embed(
                title="❌ Mission Failed",
                description=f"🛡️ {member.mention} fought back and ambushed your operation! You barely escaped with your life.\n💸 **Penalty:** Lost `$ {penalty:,}` credits in equipment fees.",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(Bounties(bot))