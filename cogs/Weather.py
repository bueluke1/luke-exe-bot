import discord
from discord.ext import commands
from discord import app_commands
import aiohttp

class Weather(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="weather", description="Check current weather conditions for any city")
    @app_commands.describe(city="The name of the city (e.g., Frederick, Tokyo)")
    async def weather(self, interaction: discord.Interaction, city: str):
        await interaction.response.defer()

        # Using wttr.in JSON API (No mandatory API key required for basic usage)
        url = f"https://wttr.in/{city}?format=j1"

        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status != 200:
                    return await interaction.followup.send("❌ Could not fetch weather data. Please check the city name.", ephemeral=True)
                
                data = await response.json()

        try:
            current = data["current_condition"][0]
            area = data["nearest_area"][0]
            
            location_name = area["areaName"][0]["value"]
            country = area["country"][0]["value"]
            temp_c = current["temp_C"]
            temp_f = current["temp_F"]
            desc = current["weatherDesc"][0]["value"]
            humidity = current["humidity"]
            wind_mph = current["windspeedMiles"]
            wind_kmh = current["windspeedKmph"]

            embed = discord.Embed(
                title=f"🌤️ Weather Forecast: {location_name}, {country}",
                color=discord.Color.blue()
            )
            embed.add_field(name="Condition", value=desc, inline=False)
            embed.add_field(name="Temperature", value=f"{temp_c}°C / {temp_f}°F", inline=True)
            embed.add_field(name="Humidity", value=f"{humidity}%", inline=True)
            embed.add_field(name="Wind Speed", value=f"{wind_mph} mph ({wind_kmh} km/h)", inline=True)
            embed.set_footer(text="Requested via LUKE.exe Neural Core")

            await interaction.followup.send(embed=embed)
        except Exception as e:
            await interaction.followup.send(f"❌ Error parsing weather information: {e}", ephemeral=True)

async def setup(bot):
    await bot.add_cog(Weather(bot))