import discord
from discord.ext import commands
from discord import app_commands
import json
import os
import re
from datetime import datetime, timedelta

MOD_DATA_FILE = "moderation_data.json"

class Moderation(commands.Cog):
    mod_group = app_commands.Group(name="mod", description="🛡️ Moderation tools", guild_only=True, default_permissions=discord.Permissions(moderate_members=True))

    def __init__(self, bot):
        self.bot = bot
        self.data = self.load_data()
        self.spam_tracker = {}  # {user_id: [timestamps]}

    def load_data(self):
        if os.path.exists(MOD_DATA_FILE):
            try:
                with open(MOD_DATA_FILE, "r") as f:
                    return json.load(f)
            except json.JSONDecodeError:
                return {}
        return {}

    def save_data(self):
        with open(MOD_DATA_FILE, "w") as f:
            json.dump(self.data, f, indent=4)

    def get_guild_data(self, guild_id):
        guild_id = str(guild_id)
        if guild_id not in self.data:
            self.data[guild_id] = {
                "infractions": {},  
                "bad_words": ["badword1", "badword2"], 
                "log_channel_id": None,
                "settings": {
                    "anti_link": True,
                    "anti_invite": True,
                    "anti_caps": True,
                    "anti_spam": True,
                    "anti_mass_mention": True,
                    "new_account_filter": True
                }
            }
        # Ensure log_channel_id key exists for existing server data entries
        if "log_channel_id" not in self.data[guild_id]:
            self.data[guild_id]["log_channel_id"] = None
        return self.data[guild_id]

    async def log_action(self, guild, title, description, color):
        g_data = self.get_guild_data(guild.id)
        log_channel_id = g_data.get("log_channel_id")
        
        channel = None
        if log_channel_id:
            channel = guild.get_channel(log_channel_id) or await guild.fetch_channel(log_channel_id)
        
        # Fallback search if channel ID isn't set yet
        if not channel:
            channel = discord.utils.get(guild.text_channels, name="admin")
            if not channel:
                return

        embed = discord.Embed(title=title, description=description, color=color, timestamp=datetime.now())
        try:
            await channel.send(embed=embed)
        except Exception:
            pass

    # --- AUTOMATED GOD-TIER SECURITY & ANTI-EXPLOIT LISTENERS ---

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return

        g_data = self.get_guild_data(message.guild.id)
        settings = g_data["settings"]
        content = message.content
        author = message.author

        if message.author.guild_permissions.manage_messages:
            return

        # 0. New Account Filter (Accounts under 7 days old)
        is_new_account = (datetime.now(message.author.created_at.tzinfo) - message.author.created_at).days < 7
        if settings.get("new_account_filter") and is_new_account:
            if "http://" in content.lower() or "https://" in content.lower() or "discord.gg" in content.lower():
                try:
                    await message.delete()
                    await message.channel.send(f"⚠️ {author.mention}, new accounts (under 7 days old) are restricted from posting links or invites.", delete_after=6)
                    return
                except Exception:
                    pass

        # 1. Anti-Mass-Mention / Raid Protection
        if settings.get("anti_mass_mention"):
            if len(message.mentions) > 4 or "@everyone" in content or "@here" in content:
                try:
                    await message.delete()
                    await author.timeout(timedelta(minutes=15), reason="Automated Security: Mass mentioning / Ping raiding")
                    await message.channel.send(f"🚫 {author.mention} has been auto-timed out for 15 minutes for mass pinging.", delete_after=7)
                    await self.log_action(message.guild, "🛡️ Auto-Mod: Mass Ping Blocked", f"{author.mention} was timed out for mass-mentioning users or roles.", discord.Color.red())
                    return
                except Exception:
                    pass

        # 2. Anti-Invite Filter
        if settings.get("anti_invite"):
            if re.search(r"(discord\.gg/|discord\.com/invite/|discordapp\.com/invite/)", content, re.IGNORECASE):
                try:
                    await message.delete()
                    await message.channel.send(f"⚠️ {author.mention}, server invites are strictly prohibited here!", delete_after=5)
                    await self.log_action(message.guild, "🛡️ Auto-Mod: Invite Blocked", f"Deleted invite link sent by {author.mention} in {message.channel.mention}.", discord.Color.orange())
                    return
                except Exception:
                    pass

        # 3. Anti-Link Filter
        if settings.get("anti_link"):
            if re.search(r"https?://(?:www\.)?[-a-zA-Z0-9@:%._\+~#=]{1,256}\.[a-zA-Z0-9()]{1,6}\b(?:[-a-zA-Z0-9()@:%_\+.~#?&//=]*)", content):
                if not any(domain in content.lower() for domain in ["tenor.com", "giphy.com", "imgur.com", "cdn.discordapp.com"]):
                    try:
                        await message.delete()
                        await message.channel.send(f"⚠️ {author.mention}, unauthorized external links are blocked!", delete_after=5)
                        await self.log_action(message.guild, "🛡️ Auto-Mod: Link Blocked", f"Deleted unauthorized link sent by {author.mention}.", discord.Color.orange())
                        return
                    except Exception:
                        pass

        # 4. Bad Word / Profanity Filter
        bad_words = g_data.get("bad_words", [])
        if any(word.lower() in content.lower() for word in bad_words):
            try:
                await message.delete()
                await message.channel.send(f"⚠️ {author.mention}, watch your language! That word is blacklisted.", delete_after=5)
                await self.log_action(message.guild, "🛡️ Auto-Mod: Profanity Blocked", f"Deleted blacklisted word message from {author.mention}.", discord.Color.orange())
                return
            except Exception:
                pass

        # 5. Anti-Caps Lock (> 70% caps and length > 8)
        if settings.get("anti_caps") and len(content) > 8:
            caps_count = sum(1 for c in content if c.isupper())
            if (caps_count / len(content)) > 0.7:
                try:
                    await message.delete()
                    await message.channel.send(f"⚠️ {author.mention}, please turn off caps lock!", delete_after=5)
                    return
                except Exception:
                    pass

        # 6. Anti-Spam / Message Flooding Protection
        if settings.get("anti_spam"):
            now = datetime.now()
            user_id = author.id
            if user_id not in self.spam_tracker:
                self.spam_tracker[user_id] = []
            
            self.spam_tracker[user_id] = [t for t in self.spam_tracker[user_id] if now - t < timedelta(seconds=5)]
            self.spam_tracker[user_id].append(now)

            if len(self.spam_tracker[user_id]) > 5:
                try:
                    await message.channel.purge(limit=6, check=lambda m: m.author.id == user_id)
                    await author.timeout(timedelta(minutes=5), reason="Automated Anti-Spam: Message flooding")
                    await message.channel.send(f"🚫 {author.mention} has been automatically timed out for 5 minutes for spamming.", delete_after=7)
                    await self.log_action(message.guild, "🛡️ Auto-Mod: Spam Timeout", f"{author.mention} was timed out for spamming chat.", discord.Color.red())
                    self.spam_tracker[user_id] = []
                except Exception:
                    pass

    # --- EMERGENCY LOCKDOWN COMMANDS ---

    @mod_group.command(name="lockdown", description="🔒 [Admin] Instantly lock down the current channel or entire server")
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.choices(scope=[
        app_commands.Choice(name="Current Channel Only", value="channel"),
        app_commands.Choice(name="Entire Server (All Text Channels)", value="server")
    ])
    async def lockdown(self, interaction: discord.Interaction, scope: str = "channel"):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        
        channels = [interaction.channel] if scope == "channel" else guild.text_channels

        for channel in channels:
            try:
                await channel.set_permissions(guild.default_role, send_messages=False)
            except Exception:
                pass

        target_name = interaction.channel.name if scope == "channel" else "Entire Server"
        embed = discord.Embed(title="🔒 EMERGENCY LOCKDOWN ACTIVATED", description=f"Scope: **{target_name}**\nTriggered by: {interaction.user.mention}\n\nMembers can no longer send messages.", color=discord.Color.dark_red())
        
        if scope == "channel":
            await interaction.channel.send(embed=embed)
        else:
            for channel in channels:
                try:
                    await channel.send(embed=embed)
                    break 
                except Exception:
                    continue

        await interaction.followup.send(f"🔒 Lockdown successfully applied to **{target_name}**.", ephemeral=True)
        await self.log_action(guild, "🚨 EMERGENCY LOCKDOWN", f"Lockdown activated for **{target_name}** by {interaction.user}.", discord.Color.dark_red())

    @mod_group.command(name="unlockdown", description="🔓 [Admin] Lift the lockdown on the current channel or entire server")
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.choices(scope=[
        app_commands.Choice(name="Current Channel Only", value="channel"),
        app_commands.Choice(name="Entire Server (All Text Channels)", value="server")
    ])
    async def unlockdown(self, interaction: discord.Interaction, scope: str = "channel"):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild
        
        channels = [interaction.channel] if scope == "channel" else guild.text_channels

        for channel in channels:
            try:
                await channel.set_permissions(guild.default_role, send_messages=None)
            except Exception:
                pass

        target_name = interaction.channel.name if scope == "channel" else "Entire Server"
        embed = discord.Embed(title="🔓 LOCKDOWN LIFTED", description=f"Normal channel operations have resumed for **{target_name}**.", color=discord.Color.green())
        
        if scope == "channel":
            await interaction.channel.send(embed=embed)

        await interaction.followup.send(f"🔓 Lockdown lifted for **{target_name}**.", ephemeral=True)
        await self.log_action(guild, "🟢 LOCKDOWN LIFTED", f"Lockdown lifted for **{target_name}** by {interaction.user}.", discord.Color.green())

    # --- MANUAL MODERATION COMMANDS ---

    @mod_group.command(name="kick", description="👢 [Mod] Kick a member from the server")
    @app_commands.checks.has_permissions(kick_members=True)
    async def kick(self, interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided"):
        if member.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
            await interaction.response.send_message("❌ You cannot kick someone with an equal or higher role than you!", ephemeral=True)
            return

        try:
            await member.kick(reason=reason)
            embed = discord.Embed(title="👢 Member Kicked", description=f"**Target:** {member.mention}\n**Moderator:** {interaction.user.mention}\n**Reason:** {reason}", color=discord.Color.orange())
            await interaction.response.send_message(embed=embed)
            await self.log_action(interaction.guild, "👢 Member Kicked", f"**{member}** was kicked by {interaction.user}.\nReason: {reason}", discord.Color.orange())
        except Exception as e:
            await interaction.response.send_message(f"❌ Failed to kick member: {e}", ephemeral=True)

    @mod_group.command(name="ban", description="🔨 [Mod] Ban a member from the server")
    @app_commands.checks.has_permissions(ban_members=True)
    async def ban(self, interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided", delete_messages_days: int = 0):
        if member.top_role >= interaction.user.top_role and interaction.user != interaction.guild.owner:
            await interaction.response.send_message("❌ You cannot ban someone with an equal or higher role than you!", ephemeral=True)
            return

        try:
            await member.ban(reason=reason, delete_message_days=delete_messages_days)
            embed = discord.Embed(title="🔨 Member Banned", description=f"**Target:** {member.mention}\n**Moderator:** {interaction.user.mention}\n**Reason:** {reason}", color=discord.Color.red())
            await interaction.response.send_message(embed=embed)
            await self.log_action(interaction.guild, "🔨 Member Banned", f"**{member}** was banned by {interaction.user}.\nReason: {reason}", discord.Color.red())
        except Exception as e:
            await interaction.response.send_message(f"❌ Failed to ban member: {e}", ephemeral=True)

    @mod_group.command(name="timeout", description="⏰ [Mod] Temporarily mute (timeout) a member")
    @app_commands.checks.has_permissions(moderate_members=True)
    @app_commands.describe(minutes="Duration in minutes", hours="Duration in hours")
    async def timeout(self, interaction: discord.Interaction, member: discord.Member, minutes: int = 0, hours: int = 0, reason: str = "No reason provided"):
        total_duration = timedelta(minutes=minutes, hours=hours)
        if total_duration.total_seconds() <= 0:
            await interaction.response.send_message("❌ Please specify a valid duration greater than 0 minutes.", ephemeral=True)
            return

        try:
            await member.timeout(total_duration, reason=reason)
            embed = discord.Embed(title="⏰ Member Timed Out", description=f"**Target:** {member.mention}\n**Duration:** {hours}h {minutes}m\n**Moderator:** {interaction.user.mention}\n**Reason:** {reason}", color=discord.Color.gold())
            await interaction.response.send_message(embed=embed)
            await self.log_action(interaction.guild, "⏰ Member Timed Out", f"**{member}** was timed out for {hours}h {minutes}m by {interaction.user}.\nReason: {reason}", discord.Color.gold())
        except Exception as e:
            await interaction.response.send_message(f"❌ Failed to timeout member: {e}", ephemeral=True)

    @mod_group.command(name="untimeout", description="🔊 [Mod] Remove a timeout from a member")
    @app_commands.checks.has_permissions(moderate_members=True)
    async def untimeout(self, interaction: discord.Interaction, member: discord.Member):
        try:
            await member.timeout(None, reason=f"Untimeouted by {interaction.user}")
            await interaction.response.send_message(f"✅ Successfully removed timeout for {member.mention}.", ephemeral=True)
            await self.log_action(interaction.guild, "🔊 Timeout Removed", f"Timeout was removed from **{member}** by {interaction.user}.", discord.Color.green())
        except Exception as e:
            await interaction.response.send_message(f"❌ Failed to untimeout member: {e}", ephemeral=True)

    @mod_group.command(name="purge", description="🧹 [Mod] Bulk delete messages in a channel")
    @app_commands.checks.has_permissions(manage_messages=True)
    async def purge(self, interaction: discord.Interaction, amount: int):
        if amount <= 0:
            await interaction.response.send_message("❌ Please provide a number greater than 0.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)
        try:
            deleted = await interaction.channel.purge(limit=amount)
            await interaction.followup.send(f"🧹 Successfully purged **{len(deleted)}** messages.", ephemeral=True)
            await self.log_action(interaction.guild, "🧹 Messages Purged", f"**{len(deleted)}** messages were purged by {interaction.user} in {interaction.channel.mention}.", discord.Color.blue())
        except Exception as e:
            await interaction.followup.send(f"❌ Failed to purge messages: {e}", ephemeral=True)

    @mod_group.command(name="warn", description="⚠️ [Mod] Issue a formal warning to a member")
    @app_commands.checks.has_permissions(manage_messages=True)
    async def warn(self, interaction: discord.Interaction, member: discord.Member, reason: str):
        guild_id = str(interaction.guild.id)
        g_data = self.get_guild_data(guild_id)
        
        user_id_str = str(member.id)
        if user_id_str not in g_data["infractions"]:
            g_data["infractions"][user_id_str] = []
        
        warning_record = {
            "moderator": interaction.user.id,
            "reason": reason,
            "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        g_data["infractions"][user_id_str].append(warning_record)
        self.save_data()

        warn_count = len(g_data["infractions"][user_id_str])

        embed = discord.Embed(title="⚠️ Warning Issued", description=f"**Target:** {member.mention}\n**Warning #{warn_count}**\n**Reason:** {reason}\n**Moderator:** {interaction.user.mention}", color=discord.Color.orange())
        await interaction.response.send_message(embed=embed)
        
        try:
            await member.send(f"⚠️ You have received a warning in **{interaction.guild.name}**.\n**Reason:** {reason}")
        except Exception:
            pass

        await self.log_action(interaction.guild, f"⚠️ Warning Issued (#{warn_count})", f"**{member}** was warned by {interaction.user}.\nReason: {reason}", discord.Color.orange())

    @mod_group.command(name="warnings", description="📋 [Mod] View a member's active warnings")
    @app_commands.checks.has_permissions(manage_messages=True)
    async def warnings(self, interaction: discord.Interaction, member: discord.Member):
        g_data = self.get_guild_data(interaction.guild.id)
        user_id_str = str(member.id)
        user_warnings = g_data["infractions"].get(user_id_str, [])

        if not user_warnings:
            await interaction.response.send_message(f"✅ {member.mention} has no recorded warnings.", ephemeral=True)
            return

        embed = discord.Embed(title=f"📋 Warnings for {member.name}", color=discord.Color.gold())
        description = ""
        for idx, w in enumerate(user_warnings, start=1):
            mod = interaction.guild.get_member(w["moderator"])
            mod_name = mod.name if mod else f"ID: {w['moderator']}"
            description += f"**{idx}.** Reason: *{w['reason']}* (By: {mod_name} on {w['date']})\n"

        embed.description = description
        await interaction.response.send_message(embed=embed, ephemeral=True)

    # --- AUTO-MOD & CONFIGURATION ---

    @mod_group.command(name="logs", description="🛡️ [Admin] Set the channel where moderation actions and logs are sent.")
    @app_commands.checks.has_permissions(administrator=True)
    async def modlog_config(self, interaction: discord.Interaction, channel: discord.TextChannel):
        g_data = self.get_guild_data(interaction.guild.id)
        g_data["log_channel_id"] = channel.id
        self.save_data()
        await interaction.response.send_message(f"🛡️ Moderation log channel successfully locked to {channel.mention}!", ephemeral=True)

    @mod_group.command(name="bad-word", description="🛡️ [Admin] Add a custom blacklisted word to the profanity filter")
    @app_commands.checks.has_permissions(administrator=True)
    async def add_bad_word(self, interaction: discord.Interaction, word: str):
        g_data = self.get_guild_data(interaction.guild.id)
        word_clean = word.lower()
        if word_clean not in g_data["bad_words"]:
            g_data["bad_words"].append(word_clean)
            self.save_data()
            await interaction.response.send_message(f"✅ Added `{word_clean}` to the automated bad word filter.", ephemeral=True)
        else:
            await interaction.response.send_message("❌ That word is already on the blacklist.", ephemeral=True)

    @mod_group.command(name="automod", description="🛡️ [Admin] Toggle specific automated security modules")
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.choices(module=[
        app_commands.Choice(name="Anti-Link", value="anti_link"),
        app_commands.Choice(name="Anti-Invite", value="anti_invite"),
        app_commands.Choice(name="Anti-Caps", value="anti_caps"),
        app_commands.Choice(name="Anti-Spam", value="anti_spam"),
        app_commands.Choice(name="Anti-Mass-Mention", value="anti_mass_mention"),
        app_commands.Choice(name="New Account Filter", value="new_account_filter")
    ])
    async def toggle_automod(self, interaction: discord.Interaction, module: str):
        g_data = self.get_guild_data(interaction.guild.id)
        current_status = g_data["settings"].get(module, True)
        g_data["settings"][module] = not current_status
        self.save_data()
        
        status_text = "Enabled" if not current_status else "Disabled"
        await interaction.response.send_message(f"🛡️ Auto-mod module **{module}** has been **{status_text}**.", ephemeral=True)

async def setup(bot):
    await bot.add_cog(Moderation(bot))