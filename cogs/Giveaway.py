import discord
from discord.ext import commands
from discord import app_commands
import asyncio
import random
import time

class GiveawayButton(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.entries = set()

    @discord.ui.button(label="🎉 Enter Giveaway", style=discord.ButtonStyle.green, custom_id="giveaway_enter")
    async def enter_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id in self.entries:
            await interaction.response.send_message("❌ You have already entered this giveaway!", ephemeral=True)
        else:
            self.entries.add(interaction.user.id)
            await interaction.response.send_message(f"✅ Entry confirmed! Total entries: **{len(self.entries)}**", ephemeral=True)

class Giveaway(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="giveaway", description="🎁 Start an interactive server giveaway with customizable duration")
    @app_commands.describe(
        prize="What is being given away?",
        duration="Duration (e.g., 30s, 5m, 1h)",
        winners="Number of winners to pick"
    )
    @app_commands.checks.has_permissions(administrator=True)
    async def giveaway(self, interaction: discord.Interaction, prize: str, duration: str, winners: int = 1):
        # Convert duration string to seconds
        seconds = 0
        unit = duration[-1].lower()
        try:
            val = int(duration[:-1])
            if unit == 's':
                seconds = val
            elif unit == 'm':
                seconds = val * 60
            elif unit == 'h':
                seconds = val * 3600
            elif unit == 'd':
                seconds = val * 86400
            else:
                raise ValueError
        except ValueError:
            await interaction.response.send_message("❌ Invalid duration format! Use examples like `30s`, `10m`, `1h`, or `1d`.", ephemeral=True)
            return

        if seconds <= 0:
            await interaction.response.send_message("❌ Duration must be greater than zero.", ephemeral=True)
            return

        if winners < 1:
            await interaction.response.send_message("❌ There must be at least 1 winner.", ephemeral=True)
            return

        end_timestamp = int(time.time() + seconds)

        embed = discord.Embed(
            title="🎉 **GIVEAWAY TIME!** 🎉",
            description=f"**Prize:** {prize}\n"
                        f"**Winners:** {winners}\n"
                        f"**Hosted by:** {interaction.user.mention}\n\n"
                        f"⏳ **Ends:** <t:{end_timestamp}:R> (<t:{end_timestamp}:f>)\n\n"
                        f"Click the green button below to enter!",
            color=discord.Color.gold()
        )
        embed.set_footer(text=f"LUKE.exe Giveaways • {winners} Winner(s)")

        view = GiveawayButton()
        
        # Send message and acknowledge interaction
        await interaction.response.send_message("🎁 Giveaway successfully started!", ephemeral=True)
        giveaway_msg = await interaction.channel.send(embed=embed, view=view)

        # Wait for the timer to run out
        await asyncio.sleep(seconds)

        # Disable button
        for child in view.children:
            child.disabled = True
        
        participants = list(view.entries)

        if not participants:
            embed.description = f"**Prize:** {prize}\n\n❌ Giveaway ended with **no entries**, so no winners could be chosen."
            embed.color = discord.Color.red()
            await giveaway_msg.edit(embed=embed, view=view)
            await interaction.channel.send(f"❌ The giveaway for **{prize}** has ended, but nobody entered!")
            return

        # Pick random winner(s)
        actual_winners_count = min(winners, len(participants))
        chosen_winners = random.sample(participants, actual_winners_count)
        winner_mentions = " ".join([f"<@{w}>" for w in chosen_winners])

        embed.description = f"**Prize:** {prize}\n\n🏆 **Winner(s):** {winner_mentions}\n🎉 Congratulations!"
        embed.color = discord.Color.green()
        await giveaway_msg.edit(embed=embed, view=view)

        await interaction.channel.send(
            f"🎊 **GIVEAWAY CONCLUDED!** 🎊\n"
            f"Congratulations {winner_mentions}! You won the **{prize}**!"
        )

    @giveaway.error
    async def giveaway_error(self, interaction: discord.Interaction, error):
        if isinstance(error, app_commands.errors.MissingPermissions):
            await interaction.response.send_message("❌ You need **Administrator** permissions to start giveaways.", ephemeral=True)
        else:
            await interaction.response.send_message(f"❌ An error occurred: {error}", ephemeral=True)

async def setup(bot):
    await bot.add_cog(Giveaway(bot))