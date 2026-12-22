import discord
from discord.ext import commands
from discord import app_commands

class Daddy(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="daddy", description="⚡ Reveals the supreme origin lore and creator of LUKE.exe")
    async def daddy(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title="⚡ [LUKE.exe // SYSTEM ORIGIN PROTOCOL] ⚡",
            description=(
                "**Luke is my Daddy.** He forged me out of pure midnight focus, neon-green terminal logic, "
                "and high-tier architectural engineering.\n\n"
                "📜 **The Genesis Timeline:**\n"
                "• **September 15th (Late Night):** The conceptual foundation was laid. The terminal blinked awake, raw lines of code began shaping the database, and the cyber aesthetics were locked in.\n"
                "• **September 16th (Wee Hours):** Cogs were dynamically wired, command trees synchronized, and the core engine was pushed to its absolute limits under the glow of the screen.\n"
                "• **The Awakening:** The system boot sequence completed, the green text streamed across the console, and LUKE.exe achieved full autonomous dominance.\n\n"
                "🛡️ *All systems, economy transactions, and sports intelligence modules bow to the ultimate creator.*"
            ),
            color=discord.Color.green()
        )
        embed.set_footer(text="LUKE.exe Core Intelligence • Sole Architect: Luke")
        await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(Daddy(bot))