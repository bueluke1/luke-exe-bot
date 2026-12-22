import discord
from discord.ext import commands
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
import aiohttp
import json
import os
import re
import random

SETTINGS_FILE = "server_settings.json"

def load_settings():
    if os.path.exists(SETTINGS_FILE):
        with open(SETTINGS_FILE, "r") as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                return {}
    return {}

def save_settings(data):
    with open(SETTINGS_FILE, "w") as f:
        json.dump(data, f, indent=4)

class WelcomeView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.waves = set()

    @discord.ui.button(label="Wave 👋 (0)", style=discord.ButtonStyle.blurple, custom_id="welcome_wave_btn")
    async def wave_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        user_id = interaction.user.id
        if user_id in self.waves:
            self.waves.remove(user_id)
            await interaction.response.send_message("👋 You un-waved.", ephemeral=True)
        else:
            self.waves.add(user_id)
            await interaction.response.send_message("👋 You waved back to the newcomer!", ephemeral=True)
        
        button.label = f"Wave 👋 ({len(self.waves)})"
        await interaction.message.edit(view=self)

class WelcomeGoodbye(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.settings = load_settings()

    def get_guild_settings(self, guild_id: int):
        str_id = str(guild_id)
        if str_id not in self.settings:
            self.settings[str_id] = {"channel_id": None, "auto_role_id": None}
        return self.settings[str_id]

    def sanitize_text(self, text: str) -> str:
        """Removes emojis and special unicode symbols that crash default PIL TrueType fonts."""
        return re.sub(r'[^\x00-\x7F]+', '', text).strip()

    async def generate_welcome_card(self, member: discord.Member, is_milestone: bool = False) -> discord.File:
        width, height = 900, 350
        card = Image.new("RGBA", (width, height), (20, 20, 25, 255))
        draw = ImageDraw.Draw(card)

        # 1. Dynamic Color Extraction (User Banner Color or Accent Color)
        accent_color = (88, 101, 242) # Discord Blurple Default
        if member.accent_color:
            accent_color = member.accent_color.to_rgb()
        elif member.color and member.color.value != 0:
            accent_color = member.color.to_rgb()

        # Left neon banner accent bar using user's theme color (or gold if milestone)
        bar_color = (255, 215, 0) if is_milestone else accent_color
        draw.rectangle([(0, 0), (25, height)], fill=bar_color)

        # Subtle gradient background block on the right
        for x in range(200, width):
            alpha = int(25 * (x / width))
            draw.line([(x, 0), (x, height)], fill=(bar_color[0], bar_color[1], bar_color[2], alpha))

        # 2. Fetch and paste member avatar with a clean border ring
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(str(member.display_avatar.with_size(256).url)) as resp:
                    if resp.status == 200:
                        avatar_bytes = await resp.read()
                        avatar = Image.open(BytesIO(avatar_bytes)).convert("RGBA")
                        avatar = avatar.resize((170, 170))
                        
                        # Circular mask for avatar
                        mask = Image.new("L", (170, 170), 0)
                        mask_draw = ImageDraw.Draw(mask)
                        mask_draw.ellipse((0, 0, 170, 170), fill=255)
                        
                        # Draw glowing border ring behind avatar
                        draw.ellipse((55, 80, 230, 255), outline=bar_color, width=4)
                        card.paste(avatar, (60, 85), mask)
        except Exception:
            pass

        # Load fonts safely with fallbacks
        def load_font(size):
            # arial on Windows, the bundled font on a Linux host, built-in as a last resort
            bundled = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts", "DejaVuSans-Bold.ttf")
            for path in ("arial.ttf", bundled):
                try:
                    return ImageFont.truetype(path, size)
                except OSError:
                    continue
            return ImageFont.load_default(size=size)

        font_title = load_font(38)
        font_sub = load_font(22)
        font_member = load_font(20)

        guild_name_text = self.sanitize_text(member.guild.name.upper())
        if len(guild_name_text) > 20:
            guild_name_text = guild_name_text[:18] + "..."

        member_name_text = self.sanitize_text(member.name)

        # Draw typography cleanly
        top_label = "🎉 MILESTONE MEMBER!" if is_milestone else "WELCOME TO"
        draw.text((270, 90), top_label, fill=(255, 215, 0) if is_milestone else (150, 150, 160), font=font_sub)
        draw.text((270, 120), guild_name_text, fill=(255, 255, 255), font=font_title)
        draw.text((270, 175), f"@{member_name_text}", fill=bar_color, font=font_sub)
        draw.text((270, 215), f"You are member #{member.guild.member_count}!", fill=(88, 242, 130), font=font_member)

        buffer = BytesIO()
        card.save(buffer, format="PNG")
        buffer.seek(0)
        return discord.File(buffer, filename="welcome_card.png")

    @commands.hybrid_group(name="config", description="Configure bot settings for your server")
    @commands.has_permissions(administrator=True)
    async def config(self, ctx):
        if ctx.invoked_subcommand is None:
            await ctx.send("Usage: `/config welcomer #channel` or `/config autorole @Role`", ephemeral=True)

    @config.command(name="welcomer", description="Set the channel where welcome and goodbye cards will be sent.")
    async def config_welcomer(self, ctx, channel: discord.TextChannel):
        guild_data = self.get_guild_settings(ctx.guild.id)
        guild_data["channel_id"] = channel.id
        save_settings(self.settings)
        
        embed = discord.Embed(
            title="⚙️ Welcomer Configured",
            description=f"Welcome and goodbye cards will now be sent to {channel.mention}!",
            color=discord.Color.green()
        )
        await ctx.send(embed=embed, ephemeral=True)

    @config.command(name="autorole", description="Set a role to automatically give to members when they join.")
    async def config_autorole(self, ctx, role: discord.Role):
        guild_data = self.get_guild_settings(ctx.guild.id)
        guild_data["auto_role_id"] = role.id
        save_settings(self.settings)
        
        embed = discord.Embed(
            title="⚙️ Auto-Role Configured",
            description=f"New members will automatically receive the {role.mention} role upon joining!",
            color=discord.Color.green()
        )
        await ctx.send(embed=embed, ephemeral=True)

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        guild_data = self.get_guild_settings(member.guild.id)
        channel_id = guild_data.get("channel_id")
        role_id = guild_data.get("auto_role_id")

        if role_id:
            role = member.guild.get_role(role_id)
            if role:
                try:
                    await member.add_roles(role, reason="Automatic Join Role")
                except discord.Forbidden:
                    pass

        # 1. Send Direct Message to New Member
        try:
            dm_embed = discord.Embed(
                title=f"Welcome to {member.guild.name}! 🎉",
                description=(
                    f"Hey {member.mention}! We're thrilled to have you join us.\n\n"
                    f"Please make sure to check out our rules and general channels.\n"
                    f"If you have any questions or need assistance, feel free to **reach out to any of our admins or the owner**!\n\n"
                    f"Enjoy your stay!"
                ),
                color=discord.Color.blurple()
            )
            dm_embed.set_footer(text=f"{member.guild.name} Support Team")
            await member.send(embed=dm_embed)
        except Exception:
            pass # DMs might be closed

        if not channel_id:
            return

        channel = member.guild.get_channel(channel_id) or await member.guild.fetch_channel(channel_id)
        if not channel:
            return

        # Check if member count hits a milestone (e.g. multiple of 50 or 100)
        is_milestone = (member.guild.member_count % 50 == 0)

        welcome_announcements = [
            (f"🚨 New survivor detected in the sector, {member.mention}! Secure the perimeter. ⚡", f"We're stoked to have you here, {member.mention}! Check out the channels and enjoy your stay."),
            (f"⚡ A wild {member.mention} dropped into **{member.guild.name}**! Time to gear up.", f"Glad you made it safely, {member.mention}. Go grab some roles and say hi!"),
            (f"🛡️ Welcome to the grid, {member.mention}. Check your inventory and make yourself at home.", f"Great to see you drop by, {member.mention}. Dive right into the community!"),
            (f"✨ Incoming transmission: {member.mention} has arrived in the zone. Good to have you here!", f"Welcome aboard, {member.mention}! Make sure to check out our rules and general chat."),
            (f"🚀 Systems online. Welcome to **{member.guild.name}**, {member.mention}!", f"Another legend enters the fray. Welcome to the family, {member.mention}!")
        ]
        selected_announcement, selected_desc = random.choice(welcome_announcements)

        if is_milestone:
            selected_announcement = f"🌟 **MILESTONE REACHED!** Everyone welcome our **{member.guild.member_count}th** member, {member.mention}! 🎊"

        try:
            card_file = await self.generate_welcome_card(member, is_milestone=is_milestone)
            embed = discord.Embed(
                description=selected_desc,
                color=discord.Color.gold() if is_milestone else (member.accent_color or discord.Color.from_rgb(88, 101, 242))
            )
            embed.set_image(url="attachment://welcome_card.png")
            embed.set_footer(text=f"{member.guild.name} • Security Level: Active • Total Population: {member.guild.member_count}")

            view = WelcomeView()
            await channel.send(content=selected_announcement, file=card_file, embed=embed, view=view)
        except Exception as e:
            print(f"Error sending welcome message: {e}")

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        guild_data = self.get_guild_settings(member.guild.id)
        channel_id = guild_data.get("channel_id")
        if not channel_id:
            return

        channel = member.guild.get_channel(channel_id) or await member.guild.fetch_channel(channel_id)
        if not channel:
            return

        goodbye_messages = [
            ("📤 Traveler Departed", f"**{member.name}** left **{member.guild.name}**. Guess they couldn't survive the first night... 💀"),
            ("📡 Signal Lost", f"**{member.name}** dropped offline and abandoned the sector."),
            ("💨 Operative Missing", f"**{member.name}** ghosted the base. Safe travels out in the wasteland!"),
            ("🚪 Extraction Complete", f"**{member.name}** left the server. Another one bites the dust."),
            ("⚠️ Disconnected", f"**{member.name}** went off-grid permanently. End of line.")
        ]
        title_text, desc_text = random.choice(goodbye_messages)

        embed = discord.Embed(
            title=title_text,
            description=desc_text,
            color=discord.Color.from_rgb(235, 69, 95)
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        embed.set_footer(text=f"Current Population: {member.guild.member_count}")
        
        try:
            await channel.send(embed=embed)
        except Exception:
            pass

async def setup(bot):
    await bot.add_cog(WelcomeGoodbye(bot))