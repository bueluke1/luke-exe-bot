import discord
from discord.ext import commands
from discord import app_commands
import json
import os
import datetime

TICKET_DATA_FILE = "tickets_data.json"

class TicketModal(discord.ui.Modal, title="Create a Support Ticket"):
    reason = discord.ui.TextInput(
        label="Reason for ticket",
        placeholder="Briefly describe what you need help with...",
        style=discord.TextStyle.paragraph,
        required=True,
        max_length=300
    )

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        
        # Load or initialize ticket data
        data = self.cog.load_data()
        guild_id = str(guild.id)
        
        if guild_id not in data:
            data[guild_id] = {"ticket_count": 0, "logs": []}

        data[guild_id]["ticket_count"] += 1
        ticket_num = data[guild_id]["ticket_count"]
        channel_name = f"ticket-{ticket_num:03d}"

        # Find category named 'tickets' (lowercase)
        category = discord.utils.get(guild.categories, name="tickets")
        
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True)
        }

        # Create private channel under the 'tickets' category
        ticket_channel = await guild.create_text_channel(
            name=channel_name,
            category=category,
            overwrites=overwrites,
            topic=f"Ticket owner: {interaction.user.id} | Reason: {self.reason.value}"
        )

        # Log entry for local JSON tracking
        log_entry = {
            "ticket_number": ticket_num,
            "user_id": interaction.user.id,
            "username": str(interaction.user),
            "channel_id": ticket_channel.id,
            "reason": self.reason.value,
            "status": "Open",
            "opened_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "closed_at": None,
            "closed_by": None
        }
        data[guild_id]["logs"].append(log_entry)
        self.cog.save_data(data)

        print(f"[LUKE.exe] 🎟️ Ticket #{ticket_num:03d} created by {interaction.user} in {guild.name} (Reason: {self.reason.value})")

        embed = discord.Embed(
            title=f"Support Ticket #{ticket_num:03d}",
            description=f"**User:** {interaction.user.mention}\n**Reason:** {self.reason.value}\n\nSupport staff will be with you shortly. Click the button below to close this ticket.",
            color=discord.Color.blurple()
        )
        embed.set_footer(text="LUKE.exe Secure Ticketing Protocol")

        view = TicketControlView(self.cog, ticket_num)
        await ticket_channel.send(content=f"{interaction.user.mention}", embed=embed, view=view)
        await interaction.followup.send(f"✅ Your private ticket has been created: {ticket_channel.mention}", ephemeral=True)


class TicketControlView(discord.ui.View):
    def __init__(self, cog, ticket_num: int):
        super().__init__(timeout=None)
        self.cog = cog
        self.ticket_num = ticket_num

    @discord.ui.button(label="🔒 Close Ticket", style=discord.ButtonStyle.danger, custom_id="close_ticket_btn")
    async def close_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("🔒 Closing ticket and updating logs...", ephemeral=True)
        
        guild_id = str(interaction.guild.id)
        data = self.cog.load_data()

        if guild_id in data:
            for log in data[guild_id]["logs"]:
                if log["ticket_number"] == self.ticket_num and log["status"] == "Open":
                    log["status"] = "Closed"
                    log["closed_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    log["closed_by"] = str(interaction.user)
                    print(f"[LUKE.exe] 🔒 Ticket #{self.ticket_num:03d} closed by {interaction.user}")
                    break
            self.cog.save_data(data)

        channel = interaction.channel
        await channel.send("⚠️ This ticket is archived. Deleting channel in 5 seconds...")
        
        import asyncio
        await asyncio.sleep(5)
        await channel.delete()


class TicketSetupView(discord.ui.View):
    def __init__(self, cog):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="🎫 Create Ticket", style=discord.ButtonStyle.success, custom_id="create_ticket_persistent")
    async def create_ticket_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        modal = TicketModal()
        modal.cog = self.cog
        await interaction.response.send_modal(modal)


class Ticket(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.bot.add_view(TicketSetupView(self))

    def load_data(self):
        if os.path.exists(TICKET_DATA_FILE):
            try:
                with open(TICKET_DATA_FILE, "r") as f:
                    return json.load(f)
            except json.JSONDecodeError:
                return {}
        return {}

    def save_data(self, data):
        with open(TICKET_DATA_FILE, "w") as f:
            json.dump(data, f, indent=4)

    @app_commands.command(name="ticket-setup", description="[Admin] Deploy the permanent ticket creation panel")
    @app_commands.default_permissions(administrator=True)
    async def ticket_setup(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title="🎟️ LUKE.exe Support Center",
            description="Need assistance or want to report an issue? Click the button below to open a private support ticket.",
            color=discord.Color.dark_embed()
        )
        embed.set_footer(text="Powered by LUKE.exe Security Architecture")
        
        view = TicketSetupView(self)
        await interaction.channel.send(embed=embed, view=view)
        await interaction.response.send_message("✅ Ticket panel deployed successfully!", ephemeral=True)

async def setup(bot):
    await bot.add_cog(Ticket(bot))