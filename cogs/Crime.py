import discord
from discord import app_commands
from discord.ext import commands
import random
import os
import json

ECON_FILE = "moderation_data.json"

class CrimeSystem(commands.Cog):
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

    def get_user_data(self, user_id):
        data = self.load_data()
        uid = str(user_id)
        if uid not in data:
            data[uid] = {
                "cash": 500, "bank": 0, 
                "bj_wins": 0, "bj_losses": 0, "bj_pushes": 0, "bj_profit": 0,
                "inventory": []
            }
            self.save_data(data)
        else:
            defaults = {"cash": 500, "bank": 0, "bj_wins": 0, "bj_losses": 0, "bj_pushes": 0, "bj_profit": 0, "inventory": []}
            updated = False
            for key, val in defaults.items():
                if key not in data[uid]:
                    data[uid][key] = val
                    updated = True
            # Normalize inventory to a list if it was saved as an old format string
            if isinstance(data[uid]["inventory"], str):
                data[uid]["inventory"] = [i.strip().strip("'\" ") for i in data[uid]["inventory"].replace("[", "").replace("]", "").split(",") if i.strip().strip("'\" ")]
                updated = True
            if updated:
                self.save_data(data)
        return data[uid]

    # 1. CRIME COMMAND (PVE - Risk vs Reward)
    @app_commands.command(name="crime", description="🥷 Commit an illegal hustle for quick cash (has a cooldown)")
    @app_commands.checks.cooldown(1, 45, key=lambda i: i.user.id)
    async def crime(self, interaction: discord.Interaction):
        hustles = [
            {"name": "hacking a corporate terminal", "success_chance": 0.60, "min_reward": 400, "max_reward": 1200, "min_fine": 200, "max_fine": 600},
            {"name": "robbing a convenience store", "success_chance": 0.50, "min_reward": 600, "max_reward": 1800, "min_fine": 300, "max_fine": 900},
            {"name": "smuggling underground cyberware", "success_chance": 0.45, "min_reward": 900, "max_reward": 2500, "min_fine": 500, "max_fine": 1200},
            {"name": "staging a high-tech bank heist", "success_chance": 0.30, "min_reward": 2000, "max_reward": 5000, "min_fine": 1000, "max_fine": 2500}
        ]

        job = random.choice(hustles)
        success = random.random() < job["success_chance"]

        data = self.load_data()
        uid = str(interaction.user.id)
        if uid not in data:
            data[uid] = {"cash": 500, "bank": 0, "bj_wins": 0, "bj_losses": 0, "bj_pushes": 0, "bj_profit": 0, "inventory": []}

        current_bal = data[uid]["cash"]

        if success:
            payout = random.randint(job["min_reward"], job["max_reward"])
            data[uid]["cash"] += payout
            self.save_data(data)
            new_bal = data[uid]["cash"]

            embed = discord.Embed(
                title="🟢 CRIME SUCCESSFUL",
                description=f"You successfully got away with **{job['name']}**!\n💰 Payout: **$ {payout:,}**\n💳 New Balance: **$ {new_bal:,}**",
                color=discord.Color.green()
            )
            await interaction.response.send_message(embed=embed)
        else:
            fine = random.randint(job["min_fine"], job["max_fine"])
            data[uid]["cash"] = max(0, current_bal - fine)
            self.save_data(data)
            new_bal = data[uid]["cash"]

            embed = discord.Embed(
                title="🔴 CRIME FAILED",
                description=f"You botched **{job['name']}** and law enforcement caught you!\n💸 Fine Paid: **$ {fine:,}**\n💳 New Balance: **$ {new_bal:,}**",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed)

    # 2. ROB COMMAND (PVP - Target other players with Shield/Security Item Checks)
    @app_commands.command(name="rob", description="🔫 Attempt to pickpocket or mug another user's wallet")
    @app_commands.describe(member="The user you want to target")
    @app_commands.checks.cooldown(1, 60, key=lambda i: i.user.id)
    async def rob(self, interaction: discord.Interaction, member: discord.Member):
        if member.id == interaction.user.id:
            return await interaction.response.send_message("`[LUKE.exe // ERROR]`: You can't rob yourself, genius.", ephemeral=True)

        data = self.load_data()
        robber_uid = str(interaction.user.id)
        victim_uid = str(member.id)

        # Ensure both users exist in data dictionary with correct defaults
        for uid in [robber_uid, victim_uid]:
            if uid not in data:
                data[uid] = {"cash": 500, "bank": 0, "bj_wins": 0, "bj_losses": 0, "bj_pushes": 0, "bj_profit": 0, "inventory": []}
            if isinstance(data[uid].get("inventory"), str):
                data[uid]["inventory"] = [i.strip().strip("'\" ") for i in data[uid]["inventory"].replace("[", "").replace("]", "").split(",") if i.strip().strip("'\" ")]

        robber_bal = data[robber_uid]["cash"]
        victim_bal = data[victim_uid]["cash"]

        if victim_bal < 200:
            return await interaction.response.send_message(f"`[LUKE.exe // ERROR]`: **{member.display_name}** is too broke to bother robbing (less than $200).", ephemeral=True)

        # --- CHECK 1: Victim's Shield Token (Auto-consumed defense) ---
        shield_name = "🛡️ Shield Token"
        if shield_name in data[victim_uid]["inventory"]:
            data[victim_uid]["inventory"].remove(shield_name)
            self.save_data(data)
            return await interaction.response.send_message(
                f"`[LUKE.exe // DEFENSE]`: Target acquired a **Shield Token**! {member.mention}'s shield completely blocked your attack and shattered into pieces.",
                ephemeral=False
            )

        # --- CHECK 2: Victim's Security Badge (Lowers success chance) ---
        success_chance = 0.45
        if "🚨 Security Badge" in data[victim_uid]["inventory"]:
            success_chance = 0.20  # Harder to pull off the heist

        success = random.random() < success_chance

        if success:
            steal_percentage = random.uniform(0.15, 0.35)
            stolen_amount = int(victim_bal * steal_percentage)

            data[robber_uid]["cash"] += stolen_amount
            data[victim_uid]["cash"] -= stolen_amount
            self.save_data(data)

            embed = discord.Embed(
                title="🥷 HEIST SUCCESSFUL",
                description=f"You successfully pickpocketed **{member.mention}** and escaped into the shadows!\n💵 Stolen: **$ {stolen_amount:,}**\n💳 Your Balance: **$ {data[robber_uid]['cash']:,}**",
                color=discord.Color.gold()
            )
            await interaction.response.send_message(embed=embed)
        else:
            fine = random.randint(200, 600)
            data[robber_uid]["cash"] = max(0, robber_bal - fine)
            self.save_data(data)

            embed = discord.Embed(
                title="🚨 CAUGHT RED-HANDED!",
                description=f"You tried to rob **{member.mention}**, but security caught you! You had to pay a bribe/fine of **$ {fine:,}** to get away.",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed)

    # Cooldown error handler for app_commands
    async def cog_app_command_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        if isinstance(error, app_commands.CommandOnCooldown):
            seconds = int(error.retry_after)
            await interaction.response.send_message(
                f"`[LUKE.exe // ERROR]`: Cooldown active. Try again in **{seconds} seconds**.",
                ephemeral=True
            )
        else:
            raise error

async def setup(bot):
    await bot.add_cog(CrimeSystem(bot))