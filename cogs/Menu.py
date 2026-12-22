"""/menu: browse every command, one category at a time, picked from a dropdown.

Built automatically from the loaded cogs, so new commands show up without edits here.
"""

import discord
from discord import app_commands
from discord.ext import commands

# Which section each cog's commands show up under. Unlisted cogs go to "Other".
SECTIONS = [
    ("💰", "Economy", ["EconomySystem", "Daily", "CryptoMarket", "CrimeSystem", "Bounties"]),
    ("🎰", "Casino & Betting", ["Blackjack", "Games", "SportsBet"]),
    ("🏆", "Levels & Progress", ["ProfileLevel", "Quests", "Achievements", "Reputation", "PetShop"]),
    ("🎉", "Fun", ["Hack", "Daddy", "AFK", "Sniping", "Spawns", "Giveaway", "Poll", "Hub", "BuildChallenge"]),
    ("🧰", "Utility", ["Info", "Weather", "News", "Translate", "Reminder", "AIBotCog", "Menu"]),
    ("🛡️", "Moderation & Setup", ["Moderation", "Automod", "Ticket", "ReactionRoles", "WelcomeGoodbye", "VoiceMaster"]),
]


def flatten(cmd) -> list[tuple[str, str]]:
    """A group becomes one line per subcommand: ('/music play', 'description')."""
    if isinstance(cmd, app_commands.Group):
        out = []
        for sub in cmd.commands:
            out.extend(flatten(sub))
        return out
    return [(f"/{cmd.qualified_name}", cmd.description or "")]


def build_pages(bot: commands.Bot) -> list[tuple[str, str, discord.Embed]]:
    section_of = {cog: (emoji, title) for emoji, title, cogs in SECTIONS for cog in cogs}
    order = [title for _, title, _ in SECTIONS] + ["Other"]
    lines_by_section: dict[tuple[str, str], list] = {}
    for cog_name, cog in bot.cogs.items():
        key = section_of.get(cog_name, ("📂", "Other"))
        for cmd in cog.get_app_commands():
            lines_by_section.setdefault(key, []).extend(flatten(cmd))

    pages = []
    for (emoji, title), lines in sorted(lines_by_section.items(), key=lambda kv: order.index(kv[0][1])):
        body = "\n".join(f"**`{name}`** — {desc}" for name, desc in sorted(set(lines)))
        if len(body) > 4000:
            body = body[:3990] + "\n…"
        embed = discord.Embed(title=f"{emoji} {title}", description=body, color=discord.Color.blurple())
        embed.set_footer(text=f"{len(lines)} commands")
        pages.append((emoji, title, embed))
    return pages


class MenuView(discord.ui.View):
    def __init__(self, author_id: int, pages, home: discord.Embed):
        super().__init__(timeout=180)
        self.author_id = author_id
        self.pages = {title: embed for _, title, embed in pages}
        self.home = home
        options = [discord.SelectOption(label="Home", emoji="🏠", value="__home")] + [
            discord.SelectOption(label=title, emoji=emoji, value=title) for emoji, title, _ in pages[:24]
        ]
        select = discord.ui.Select(placeholder="Pick a category…", options=options)
        select.callback = self.pick
        self.add_item(select)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("Run `/menu` to open your own.", ephemeral=True)
            return False
        return True

    async def pick(self, interaction: discord.Interaction):
        value = interaction.data["values"][0]
        embed = self.home if value == "__home" else self.pages[value]
        await interaction.response.edit_message(embed=embed, view=self)


class Menu(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="menu", description="📖 Browse every command the bot has")
    async def menu(self, interaction: discord.Interaction):
        pages = build_pages(self.bot)
        total = sum(int(e.footer.text.split()[0]) for _, _, e in pages)
        home = discord.Embed(
            title="🤖 LUKE.exe Command Menu",
            description=(
                f"**{total}** commands across **{len(pages)}** categories.\n"
                "Pick a category from the dropdown below.\n\n"
                + "\n".join(f"{emoji} **{title}**" for emoji, title, _ in pages)
            ),
            color=discord.Color.blurple(),
        )
        if self.bot.user:
            home.set_thumbnail(url=self.bot.user.display_avatar.url)
        await interaction.response.send_message(embed=home, view=MenuView(interaction.user.id, pages, home), ephemeral=True)


async def setup(bot):
    await bot.add_cog(Menu(bot))
