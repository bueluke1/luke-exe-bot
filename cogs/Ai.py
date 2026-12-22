import discord
from discord.ext import commands
from discord import app_commands
import os
from google import genai
from google.genai import errors

class AIBotCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            print("⚠️ [LUKE.exe Warning] GEMINI_API_KEY not found in environment variables.")
            self.client = None
        else:
            self.client = genai.Client(api_key=api_key)

    @app_commands.command(name="ai", description="🤖 Ask LUKE.exe Neural Core powered by Google Gemini")
    @app_commands.describe(prompt="What would you like to ask the neural core?")
    async def ai_query(self, interaction: discord.Interaction, prompt: str):
        await interaction.response.defer(thinking=True)

        if not self.client:
            await interaction.followup.send("❌ **[LUKE.exe Error]** `GEMINI_API_KEY` is missing from environment variables.", ephemeral=True)
            return

        try:
            # Using the highly stable gemini-3.5-flash-lite model to avoid traffic spikes
            # .aio is the non-blocking client, so the rest of the bot keeps running while Gemini thinks.
            response = await self.client.aio.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
            )
            
            if not response or not response.text:
                await interaction.followup.send("⚠️ **[LUKE.exe API Error]** The neural core returned an empty response.", ephemeral=True)
                return

            text = response.text
            if len(text) > 3800:
                text = text[:3790] + "\n…"
            embed = discord.Embed(
                title="🤖 **LUKE.exe Neural Core**",
                description=f"**Q:** {prompt[:200]}\n\n{text}",
                color=discord.Color.blue()
            )
            embed.set_footer(text=f"Requested by {interaction.user.display_name} • Powered by Google Gemini")
            
            await interaction.followup.send(embed=embed)

        except errors.APIError as e:
            await interaction.followup.send(f"⚠️ **[LUKE.exe API Error]** `{e.message}`", ephemeral=True)
        except Exception as e:
            await interaction.followup.send(f"❌ **[LUKE.exe Error]** An unexpected error occurred: `{str(e)}`", ephemeral=True)

async def setup(bot):
    await bot.add_cog(AIBotCog(bot))