"""EXE Games hub features: live member counter, weekly leaderboards,
hall of fame (5 stars), /hub patchnotes and the weekly build challenge."""

import asyncio
import json
import os
import time
from datetime import datetime, timezone

import discord
from discord import app_commands
from discord.ext import commands, tasks

GUILD_ID = int(os.getenv("HUB_GUILD_ID") or 0)  # home server, set in .env
ACTIVITY_FILE = "hub_activity.json"
HOF_FILE = "hub_hall_of_fame.json"
LEVELS_FILE = "levels.json"
STAR = "⭐"
STARS_NEEDED = 5
GREEN = 0x22D36B

UPDATE_CHANNELS = {
    "cf": ("📢-│-cf-updates", "🦠 Cell Fury", "🦠 Cell Fury 2027", 0x9B59B6),
    "realm": ("📢-│-realm-updates", "🧱 BuildHaven", "🧱 BuildHaven Realm", 0xE67E22),
}


def load(path: str, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return default


def save(path: str, data) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def week_key(now: datetime) -> str:
    year, week, _ = now.isocalendar()
    return f"{year}-W{week:02d}"


class Hub(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.activity = load(ACTIVITY_FILE, {"week": week_key(datetime.now(timezone.utc)), "counts": {}, "posted": ""})
        self.dirty = False
        self.renames: list[float] = []
        self.pending: asyncio.Task | None = None
        self.member_counter.start()
        self.leaderboard_loop.start()
        self.flush_activity.start()

    def cog_unload(self):
        self.member_counter.cancel()
        self.leaderboard_loop.cancel()
        self.flush_activity.cancel()
        if self.pending:
            self.pending.cancel()
        save(ACTIVITY_FILE, self.activity)

    def guild(self) -> discord.Guild | None:
        return self.bot.get_guild(GUILD_ID)

    @staticmethod
    def channel(guild: discord.Guild, name: str):
        return discord.utils.get(guild.channels, name=name)

    # ------------------------------------------------------------ member counter
    # Updates the moment someone joins or leaves. Discord allows 2 channel renames
    # per 10 minutes, so a burst of joins is caught up as soon as Discord allows.
    RENAME_WINDOW = 600

    async def refresh_counter(self):
        guild = self.guild()
        if guild is None:
            return
        counter = next((c for c in guild.voice_channels if c.name.startswith("👥 Members:")), None)
        name = f"👥 Members: {guild.member_count}"
        if counter is None or counter.name == name:
            return
        now = time.monotonic()
        self.renames = [t for t in self.renames if now - t < self.RENAME_WINDOW]
        if len(self.renames) >= 2:
            # Out of renames: try again when the oldest one expires.
            if self.pending is None or self.pending.done():
                wait = self.RENAME_WINDOW - (now - self.renames[0]) + 2
                self.pending = asyncio.create_task(self._retry_counter(wait))
            return
        self.renames.append(now)
        await counter.edit(name=name, reason="Live member count")

    async def _retry_counter(self, wait: float):
        await asyncio.sleep(wait)
        await self.refresh_counter()

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if member.guild.id == GUILD_ID:
            await self.refresh_counter()

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        if member.guild.id == GUILD_ID:
            await self.refresh_counter()

    @tasks.loop(minutes=10)
    async def member_counter(self):
        await self.refresh_counter()  # safety net

    @member_counter.before_loop
    async def _wait_counter(self):
        await self.bot.wait_until_ready()

    # ------------------------------------------------------------ activity + leaderboards
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild or message.guild.id != GUILD_ID:
            return
        uid = str(message.author.id)
        self.activity["counts"][uid] = self.activity["counts"].get(uid, 0) + 1
        self.dirty = True

    @tasks.loop(minutes=2)
    async def flush_activity(self):
        if self.dirty:
            save(ACTIVITY_FILE, self.activity)
            self.dirty = False

    @tasks.loop(hours=1)
    async def leaderboard_loop(self):
        now = datetime.now(timezone.utc)
        # Post once each Monday (UTC) for the week that just ended.
        if now.weekday() == 0 and self.activity.get("posted") != week_key(now):
            await self.post_leaderboard()
            self.activity = {"week": week_key(now), "counts": {}, "posted": week_key(now)}
            save(ACTIVITY_FILE, self.activity)

    @leaderboard_loop.before_loop
    async def _wait_lb(self):
        await self.bot.wait_until_ready()

    def leaderboard_embed(self, guild: discord.Guild) -> discord.Embed:
        medals = ["🥇", "🥈", "🥉"] + [f"`#{i}`" for i in range(4, 11)]

        def name(uid: str) -> str:
            m = guild.get_member(int(uid))
            return m.mention if m else "someone who left"

        counts = sorted(self.activity["counts"].items(), key=lambda kv: -kv[1])[:10]
        chat = "\n".join(f"{medals[i]} {name(u)}: **{n}** messages" for i, (u, n) in enumerate(counts)) \
            or "Quiet week. Be the first on the board next week!"

        users = load(LEVELS_FILE, {}).get(str(GUILD_ID), {}).get("users", {})
        top = sorted(users.items(), key=lambda kv: (-kv[1].get("level", 0), -kv[1].get("xp", 0)))[:5]
        levels = "\n".join(f"{medals[i]} {name(u)}: level **{d.get('level', 0)}** ({d.get('xp', 0)} XP)"
                           for i, (u, d) in enumerate(top)) or "No levels yet: chat in voice and text to earn XP."

        e = discord.Embed(title="🏆 Weekly Leaderboard", color=0xF1C40F,
                          description=f"Week **{self.activity.get('week', '')}**")
        e.add_field(name="💬 Top chatters this week", value=chat, inline=False)
        e.add_field(name="⭐ Level leaders", value=levels, inline=False)
        e.set_footer(text="EXE Games • Resets every Monday")
        return e

    async def post_leaderboard(self):
        guild = self.guild()
        if guild is None:
            return
        ch = self.channel(guild, "🏆-│-leaderboards")
        if ch:
            await ch.send(embed=self.leaderboard_embed(guild))

    # ------------------------------------------------------------ hall of fame
    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent):
        if payload.guild_id != GUILD_ID or str(payload.emoji) != STAR:
            return
        hof = load(HOF_FILE, {})
        if str(payload.message_id) in hof:
            return
        guild = self.guild()
        source = guild.get_channel_or_thread(payload.channel_id) if guild else None
        if source is None:
            return
        try:
            message = await source.fetch_message(payload.message_id)
        except discord.HTTPException:
            return
        stars = next((r.count for r in message.reactions if str(r.emoji) == STAR), 0)
        if stars < STARS_NEEDED or message.author.bot:
            return
        target = self.channel(guild, "⭐-│-hall-of-fame")
        if target is None:
            return
        title = source.name if isinstance(source, discord.Thread) else None
        e = discord.Embed(description=(f"**{title}**\n" if title else "") + (message.content[:3500] or ""),
                          color=0xF1C40F, timestamp=message.created_at)
        e.set_author(name=message.author.display_name, icon_url=message.author.display_avatar.url)
        image = next((a.url for a in message.attachments if a.content_type and a.content_type.startswith("image")), None)
        if image:
            e.set_image(url=image)
        e.add_field(name="Original", value=f"[Jump to post]({message.jump_url}) in {source.mention}")
        e.set_footer(text=f"{STAR} {stars} • EXE Games Hall of Fame")
        posted = await target.send(embed=e)
        hof[str(payload.message_id)] = posted.id
        save(HOF_FILE, hof)

    # ------------------------------------------------------------ commands
    hub = app_commands.Group(name="hub", description="EXE Games hub tools")

    @hub.command(name="patchnotes", description="Post patch notes to a game's updates channel and ping its role")
    @app_commands.describe(game="Which game", title="Short title, e.g. v1.2: Daily mode",
                           notes="The changes. Use ; to start a new line")
    @app_commands.choices(game=[app_commands.Choice(name="Cell Fury 2027", value="cf"),
                                app_commands.Choice(name="BuildHaven Realm", value="realm")])
    @app_commands.checks.has_permissions(administrator=True)
    async def patchnotes(self, interaction: discord.Interaction, game: app_commands.Choice[str], title: str, notes: str):
        msg = await post_patch_notes(interaction.guild, game.value, title, notes.replace(";", "\n"))
        await interaction.response.send_message(f"✅ Posted: {msg.jump_url}", ephemeral=True)

    @hub.command(name="leaderboard", description="Show this week's leaderboard so far")
    async def leaderboard(self, interaction: discord.Interaction):
        await interaction.response.send_message(embed=self.leaderboard_embed(interaction.guild), ephemeral=True)


async def post_patch_notes(guild: discord.Guild, game: str, title: str, notes: str) -> discord.Message:
    ch_name, role_name, label, color = UPDATE_CHANNELS[game]
    ch = discord.utils.get(guild.channels, name=ch_name)
    role = discord.utils.get(guild.roles, name=role_name)
    e = discord.Embed(title=f"📢 {title}", description=notes[:4000], color=color,
                      timestamp=datetime.now(timezone.utc))
    e.set_author(name=label)
    e.set_footer(text="EXE Games patch notes")
    msg = await ch.send(content=role.mention if role else None, embed=e,
                        allowed_mentions=discord.AllowedMentions(roles=True))
    if isinstance(ch, discord.TextChannel) and ch.is_news():
        try:
            await msg.publish()  # pushes it to servers that follow the channel
        except discord.HTTPException:
            pass
    return msg


CHALLENGE_FILE = "hub_challenge.json"
CHAMPION_ROLE = "🏆 Build Champion"
THEMES = [
    "Floating sky island", "Underwater base", "Medieval castle gate", "Cozy winter cabin", "Treehouse village",
    "Desert pyramid", "Steampunk airship", "Haunted mansion", "Japanese garden", "Volcano lair",
    "Lighthouse on a cliff", "Mushroom house", "Modern villa", "Pirate ship", "Wizard tower",
    "Redstone contraption", "Farm that looks good", "Bridge over a ravine", "Market stall", "Ruined temple",
    "Dragon statue", "Nether portal makeover", "Train station", "Secret hideout", "Space rocket",
]


class BuildChallenge(commands.Cog):
    """A new BuildHaven theme every Saturday. Members post builds in the thread
    and react ⭐; the build with the most stars wins the Build Champion role."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.loop.start()

    def cog_unload(self):
        self.loop.cancel()

    @tasks.loop(hours=1)
    async def loop(self):
        now = datetime.now(timezone.utc)
        state = load(CHALLENGE_FILE, {})
        if now.weekday() == 5 and now.hour >= 16 and state.get("week") != week_key(now):
            guild = self.bot.get_guild(GUILD_ID)
            if guild:
                await self.run_challenge(guild)

    @loop.before_loop
    async def _wait(self):
        await self.bot.wait_until_ready()

    async def crown_winner(self, guild: discord.Guild, state: dict) -> discord.Member | None:
        thread = guild.get_thread(state.get("thread_id", 0))
        if thread is None:
            try:
                thread = await guild.fetch_channel(state["thread_id"])
            except (KeyError, discord.HTTPException):
                return None
        best, best_stars = None, 0
        async for m in thread.history(limit=500):
            if m.author.bot or m.id == thread.id:
                continue
            stars = next((r.count for r in m.reactions if str(r.emoji) == STAR), 0)
            if stars > best_stars:
                best, best_stars = m, stars
        if best is None:
            return None
        role = discord.utils.get(guild.roles, name=CHAMPION_ROLE) or await guild.create_role(
            name=CHAMPION_ROLE, color=discord.Color(0xF1C40F), hoist=True, reason="Build challenge winner")
        for member in role.members:
            await member.remove_roles(role, reason="New build champion")
        winner = guild.get_member(best.author.id)
        if winner:
            await winner.add_roles(role, reason="Won the build challenge")
        await thread.send(f"🏆 **{best.author.mention} wins \"{state.get('theme')}\"** with {best_stars} ⭐! "
                          f"[See the build]({best.jump_url})")
        return winner

    async def run_challenge(self, guild: discord.Guild) -> discord.Thread:
        state = load(CHALLENGE_FILE, {})
        winner = await self.crown_winner(guild, state) if state.get("thread_id") else None
        used = state.get("used", [])
        theme = next((t for t in THEMES if t not in used), None) or THEMES[0]
        used = (used + [theme])[-len(THEMES) + 1:]
        forum = discord.utils.get(guild.forums, name="📸-│-showcase")
        tag = next((t for t in forum.available_tags if "BuildHaven" in t.name), None)
        role = discord.utils.get(guild.roles, name="🧱 BuildHaven")
        e = discord.Embed(title=f"🧱 Build Challenge: {theme}", color=0xE67E22, description=(
            f"This week's theme is **{theme}**.\n\n"
            "1. Build it on BuildHaven Realm\n"
            "2. Post a screenshot in this thread\n"
            "3. React ⭐ to your favorite builds\n\n"
            f"Most ⭐ by next Saturday wins the **{CHAMPION_ROLE}** role."
            + (f"\n\nLast week's champion: {winner.mention} 👑" if winner else "")))
        e.set_footer(text="EXE Games • New theme every Saturday")
        created = await forum.create_thread(name=f"🧱 Build Challenge: {theme}", embed=e,
                                            content=role.mention if role else None,
                                            applied_tags=[tag] if tag else [],
                                            allowed_mentions=discord.AllowedMentions(roles=True))
        save(CHALLENGE_FILE, {"week": week_key(datetime.now(timezone.utc)), "thread_id": created.thread.id,
                              "theme": theme, "used": used})
        return created.thread

    @app_commands.command(name="build-challenge", description="Start this week's build challenge now (crowns last week's winner)")
    @app_commands.checks.has_permissions(administrator=True)
    async def start_now(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        thread = await self.run_challenge(interaction.guild)
        await interaction.followup.send(f"✅ Started: {thread.mention}", ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Hub(bot))
    await bot.add_cog(BuildChallenge(bot))
