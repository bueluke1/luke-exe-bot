import discord
from discord.ext import commands
from discord import app_commands
import aiohttp

class Translate(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="translate", description="Translate text into any language")
    @app_commands.describe(text="The text you want to translate", lang="Target language code (e.g., es for Spanish, fr for French, ja for Japanese)")
    async def translate(self, interaction: discord.Interaction, text: str, lang: str = "en"):
        await interaction.response.defer()

        api_url = f"https://api.mymemory.translated.net/get?q={text}&langpair=auto|{lang}"

        async with aiohttp.ClientSession() as session:
            async with session.get(api_url) as resp:
                if resp.status != 200:
                    return await interaction.followup.send("❌ Translation service is currently unavailable.", ephemeral=True)
                data = await resp.json()

        try:
            translated_text = data["responseData"]["translatedText"]
            match_score = data.get("responseData", {}).get("match", 0)

            embed = discord.Embed(
                title="🌐 Translation Matrix",
                color=discord.Color.purple()
            )
            embed.add_field(name="Original Text", value=text, inline=False)
            embed.add_field(name=f"Translated ({lang.upper()})", value=translated_text, inline=False)
            embed.set_footer(text=f"LUKE.exe Linguistics Engine | Match Confidence: {int(match_score * 100)}%")

            await interaction.followup.send(embed=embed)
        except Exception as e:
            await interaction.followup.send(f"❌ Failed to parse translation response: {e}", ephemeral=True)

async def setup(bot):
    await bot.add_cog(Translate(bot))