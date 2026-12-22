import discord
from discord.ext import commands
from discord import app_commands
import re
import sqlite3

class Automod(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.init_db()
        
        # Banned words / phishing links
        self.blocked_words = ["badword1", "badword2", "scamlink.com"]
        
        # Discord invite detector
        self.invite_regex = re.compile(
            r"(https?://)?(www\.)?(discord\.(gg|io|me|li|link|plus)|discord\.com/invite|discordapp\.com/invite)/\w+"
        )
        
        # Invite cache for invite tracking
        self.invite_cache = {}

    def init_db(self):
        """Initialize SQLite database for persistent logging configurations"""
        self.conn = sqlite3.connect("admin_suite.db")
        self.cursor = self.conn.cursor()
        
        # Table for log channel configurations per guild
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS guild_configs (
                guild_id INTEGER PRIMARY KEY,
                log_channel_id INTEGER
            )
        """)
        self.conn.commit()

    async def cog_load(self):
        """Cache existing invite codes when cog loads"""
        for guild in self.bot.guilds:
            try:
                self.invite_cache[guild.id] = await guild.invites()
            except discord.Forbidden:
                pass

    def get_log_channel(self, guild):
        """Fetch log channel from database or fallback to default names"""
        self.cursor.execute("SELECT log_channel_id FROM guild_configs WHERE guild_id = ?", (guild.id,))
        row = self.cursor.fetchone()
        if row and row[0]:
            channel = guild.get_channel(row[0])
            if channel:
                return channel
        
        return (
            discord.utils.get(guild.text_channels, name="admin") or
            discord.utils.get(guild.text_channels, name="admin-logs") or
            discord.utils.get(guild.text_channels, name="mod-logs")
        )

    async def send_log(self, guild, title, color, fields):
        """Helper to send structured embed logs"""
        log_channel = self.get_log_channel(guild)
        if not log_channel:
            return
        
        embed = discord.Embed(
            title=title,
            color=color,
            timestamp=discord.utils.utcnow()
        )
        for name, value in fields:
            embed.add_field(name=name, value=value, inline=False)
        
        try:
            await log_channel.send(embed=embed)
        except discord.Forbidden:
            pass

    # ==========================================
    # ⚙️ CONFIGURATION SLASH COMMAND
    # ==========================================

    @app_commands.command(name="config_logs", description="Permanently set the admin log channel for this server.")
    @app_commands.checks.has_permissions(administrator=True)
    async def config_logs(self, interaction: discord.Interaction, channel: discord.TextChannel):
        self.cursor.execute(
            "INSERT OR REPLACE INTO guild_configs (guild_id, log_channel_id) VALUES (?, ?)",
            (interaction.guild.id, channel.id)
        )
        self.conn.commit()
        
        await interaction.response.send_message(f"✅ Successfully saved and set the admin log channel to {channel.mention}!", ephemeral=True)
        await self.send_log(
            interaction.guild,
            "⚙️ Log Channel Reconfigured",
            discord.Color.gold(),
            [("Configured By", f"{interaction.user.mention} (`{interaction.user.id}`)"),
             ("New Channel", channel.mention)]
        )

    # ==========================================
    # 📡 COMMAND AUDIT & AUTOMOD
    # ==========================================

    @commands.Cog.listener()
    async def on_command(self, ctx):
        if not ctx.guild:
            return
        fields = [
            ("Executor", f"{ctx.author.mention} (`{ctx.author.id}`)"),
            ("Command Executed", f"`{ctx.message.content}`"),
            ("Channel", ctx.channel.mention)
        ]
        await self.send_log(ctx.guild, "🛠️ Command Executed", discord.Color.blue(), fields)

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.author.bot or not message.guild:
            return

        if message.author.guild_permissions.manage_messages:
            return

        content = message.content.lower()
        deleted = False
        reason = ""

        if self.invite_regex.search(content):
            reason = "Unauthorized Discord Invite Link"
            deleted = True

        if not deleted:
            for word in self.blocked_words:
                if word in content:
                    reason = f"Blocked Word / Link (`{word}`)"
                    deleted = True
                    break

        if not deleted and len(message.mentions) > 5:
            reason = "Mass Mention Spam (>5 mentions)"
            deleted = True

        if deleted:
            try:
                await message.delete()
                fields = [
                    ("User", f"{message.author.mention} (`{message.author.id}`)"),
                    ("Reason", reason),
                    ("Channel", message.channel.mention),
                    ("Message Content", message.content[:1024] if message.content else "[No Text]")
                ]
                await self.send_log(message.guild, "🚨 AutoMod Interception", discord.Color.red(), fields)
                
                warn_msg = await message.channel.send(f"{message.author.mention}, your message was removed: **{reason}**.")
                await warn_msg.delete(delay=5)
            except discord.Forbidden:
                pass

        await self.bot.process_commands(message)

    # ==========================================
    # 💬 MESSAGE EVENT LOGS
    # ==========================================

    @commands.Cog.listener()
    async def on_message_delete(self, message):
        if not message.guild or message.author.bot:
            return
        fields = [
            ("Author", f"{message.author.mention} (`{message.author.id}`)"),
            ("Channel", message.channel.mention),
            ("Content", message.content[:1024] if message.content else "[Image/Embed Only]")
        ]
        await self.send_log(message.guild, "🗑️ Message Deleted", discord.Color.orange(), fields)

    @commands.Cog.listener()
    async def on_message_edit(self, before, after):
        if not before.guild or before.author.bot or before.content == after.content:
            return
        fields = [
            ("Author", f"{before.author.mention} (`{before.author.id}`)"),
            ("Channel", before.channel.mention),
            ("Before", before.content[:500] if before.content else "[None]"),
            ("After", after.content[:500] if after.content else "[None]")
        ]
        await self.send_log(before.guild, "✏️ Message Edited", discord.Color.gold(), fields)

    # ==========================================
    # 👥 MEMBER & INVITE LOGS
    # ==========================================

    @commands.Cog.listener()
    async def on_member_join(self, member):
        try:
            old_invites = self.invite_cache.get(member.guild.id, [])
            new_invites = await member.guild.invites()
            self.invite_cache[member.guild.id] = new_invites
            
            used_invite = None
            for new_inv in new_invites:
                for old_inv in old_invites:
                    if new_inv.code == old_inv.code and new_inv.uses > old_inv.uses:
                        used_invite = new_inv
                        break
                if used_invite:
                    break

            fields = [
                ("User", f"{member.mention} (`{member.id}`)"),
                ("Account Created", member.created_at.strftime("%Y-%m-%d %H:%M UTC"))
            ]
            if used_invite:
                inviter = used_invite.inviter
                fields.append(("Invite Code", f"`{used_invite.code}` (Created by {inviter.mention if inviter else 'Unknown'})"))
            else:
                fields.append(("Invite Code", "Vanity URL / Unknown"))

            await self.send_log(member.guild, "📥 Member Joined", discord.Color.green(), fields)
        except Exception:
            pass

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        fields = [("Member Left", f"{member.name} (`{member.id}`)")]
        await self.send_log(member.guild, "📤 Member Left", discord.Color.dark_grey(), fields)

    @commands.Cog.listener()
    async def on_member_ban(self, guild, user):
        fields = [("Banned User", f"{user.name} (`{user.id}`)")]
        await self.send_log(guild, "🔨 Member Banned", discord.Color.dark_red(), fields)

    @commands.Cog.listener()
    async def on_member_unban(self, guild, user):
        fields = [("Unbanned User", f"{user.name} (`{user.id}`)")]
        await self.send_log(guild, "🤝 Member Unbanned", discord.Color.blurple(), fields)

    @commands.Cog.listener()
    async def on_member_update(self, before, after):
        if before.nick != after.nick:
            fields = [
                ("User", f"{after.mention} (`{after.id}`)"),
                ("Old Nickname", before.nick or "None"),
                ("New Nickname", after.nick or "None")
            ]
            await self.send_log(after.guild, "🏷️ Nickname Updated", discord.Color.teal(), fields)

        if before.roles != after.roles:
            added = [r.mention for r in after.roles if r not in before.roles]
            removed = [r.mention for r in before.roles if r not in after.roles]
            
            fields = [("User", f"{after.mention} (`{after.id}`)")]
            if added:
                fields.append(("Role(s) Added", ", ".join(added)))
            if removed:
                fields.append(("Role(s) Removed", ", ".join(removed)))
                
            await self.send_log(after.guild, "🎭 Member Roles Changed", discord.Color.purple(), fields)

    # ==========================================
    # 🏛️ SERVER INFRASTRUCTURE LOGS
    # ==========================================

    @commands.Cog.listener()
    async def on_guild_channel_create(self, channel):
        fields = [("Channel Name", f"#{channel.name}"), ("Type", str(channel.type).capitalize())]
        await self.send_log(channel.guild, "📁 Channel Created", discord.Color.blue(), fields)

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel):
        fields = [("Channel Name", f"#{channel.name}"), ("Type", str(channel.type).capitalize())]
        await self.send_log(channel.guild, "🗑️ Channel Deleted", discord.Color.dark_orange(), fields)

    @commands.Cog.listener()
    async def on_guild_role_create(self, role):
        fields = [("Role Name", role.name), ("Role ID", f"`{role.id}`")]
        await self.send_log(role.guild, "✨ Role Created", discord.Color.magenta(), fields)

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role):
        fields = [("Role Name", role.name)]
        await self.send_log(role.guild, "❌ Role Deleted", discord.Color.dark_magenta(), fields)

    # ==========================================
    # 🔊 VOICE CHANNEL LOGS
    # ==========================================

    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        if before.channel != after.channel:
            if before.channel is None:
                fields = [("User", f"{member.mention}"), ("Joined Voice Channel", after.channel.name)]
                await self.send_log(member.guild, "🔊 Joined Voice Channel", discord.Color.light_grey(), fields)
            elif after.channel is None:
                fields = [("User", f"{member.mention}"), ("Left Voice Channel", before.channel.name)]
                await self.send_log(member.guild, "🔇 Left Voice Channel", discord.Color.light_grey(), fields)
            else:
                fields = [
                    ("User", f"{member.mention}"),
                    ("Moved From", before.channel.name),
                    ("Moved To", after.channel.name)
                ]
                await self.send_log(member.guild, "🔄 Switched Voice Channel", discord.Color.light_grey(), fields)

async def setup(bot):
    await bot.add_cog(Automod(bot))