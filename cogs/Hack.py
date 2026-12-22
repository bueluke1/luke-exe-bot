import discord
from discord.ext import commands
from discord import app_commands
import random
import asyncio

class Hack(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="hack", description="💻 [CYBER-OP] Breach a secure terminal firewall to steal crypto credits")
    async def hack(self, interaction: discord.Interaction):
        # Generate a random 4-character hex code
        target_code = "".join(random.choices("0123456789ABCDEF", k=4))
        
        embed = discord.Embed(
            title="💻 **LUKE.exe Terminal • Firewall Breach**",
            description="A secure mainframe has been targeted.\nGuess the **4-character Hex Code** to bypass security!\n\n⏳ **Time Limit:** 30 Seconds\n💬 *Type your 4-character guess in chat!*",
            color=discord.Color.dark_red()
        )
        embed.set_footer(text="System Warning: Trace countermeasures active.")
        await interaction.response.send_message(embed=embed)

        def check(m):
            return m.author == interaction.user and m.channel == interaction.channel and len(m.content.strip()) == 4

        attempts = 3
        success = False

        for attempt in range(1, attempts + 1):
            try:
                msg = await self.bot.wait_for("message", timeout=30.0, check=check)
                user_guess = msg.content.strip().upper()

                try:
                    await msg.delete()
                except Exception:
                    pass

                if user_guess == target_code:
                    success = True
                    break
                else:
                    matches = sum(1 for a, b in zip(user_guess, target_code) if a == b)
                    await interaction.followup.send(
                        f"⚠️ **Attempt {attempt}/{attempts}:** Incorrect code `[{user_guess}]`. Cipher matches: **{matches}/4**. Try again!",
                        ephemeral=True
                    )
            except asyncio.TimeoutError:
                break

        if success:
            reward = random.randint(500, 2500)
            win_embed = discord.Embed(
                title="🟢 **BREACH SUCCESSFUL**",
                description=f"You bypassed the mainframe firewall!\nCipher Cracked: `{target_code}`\n💰 Loot Acquired: **${reward:,} Credits**",
                color=discord.Color.green()
            )
            await interaction.followup.send(embed=win_embed)
        else:
            fail_embed = discord.Embed(
                title="🔴 **TERMINAL LOCKOUT**",
                description=f"Trace detected! The firewall locked you out.\nThe correct cipher was: `{target_code}`",
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=fail_embed)

async def setup(bot):
    await bot.add_cog(Hack(bot))