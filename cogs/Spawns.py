import json
import discord
from discord.ext import commands, tasks
import random

SPAWN_ITEMS = {
    "ruby_necklace": {"name": "💎 Ruby Necklace", "chance": 0.05},
    "gold_bar": {"name": "🪙 Solid Gold Bar", "chance": 0.08},
    "diamond_ring": {"name": "💍 Diamond Ring", "chance": 0.03},
    "silver_coin": {"name": "🥈 Ancient Silver Coin", "chance": 0.12},
    "rolex_watch": {"name": "⌚ Luxury Gold Watch", "chance": 0.06},
    "platinum_chain": {"name": "⛓️ Platinum Chain", "chance": 0.07},
    "emerald_brooch": {"name": "🟢 Emerald Brooch", "chance": 0.05},
    "sapphire_gem": {"name": "🔵 Raw Sapphire", "chance": 0.08},
    "pearl_earrings": {"name": "🦪 Pearl Earrings", "chance": 0.10},
    "crypto_hardware": {"name": "💾 Cold Storage Drive", "chance": 0.04},
    "cyber_deck": {"name": "💻 Cyber Deck", "chance": 0.03},
    "neural_stim": {"name": "⚡ Neural Stim", "chance": 0.15},
    "energy_cell": {"name": "🔋 High-Yield Energy Cell", "chance": 0.12},
    "laser_pistol": {"name": "🔫 Compact Laser Pistol", "chance": 0.05},
    "smart_drone": {"name": "🛸 Recon Drone", "chance": 0.04},
    "hacked_badge": {"name": "🎫 Security Bypass Badge", "chance": 0.07},
    "holo_projector": {"name": "📽️ Portable Holo-Projector", "chance": 0.06},
    "titanium_plate": {"name": "🛡️ Titanium Armor Plate", "chance": 0.08},
    "silk_suit": {"name": "🧥 Tailored Silk Suit", "chance": 0.09},
    "designer_shades": {"name": "🕶️ Smart HUD Shades", "chance": 0.10},
    "synthetic_whiskey": {"name": "🥃 Aged Synthetic Whiskey", "chance": 0.14},
    "rare_vinyl": {"name": "🎶 Vintage Vinyl Record", "chance": 0.11},
    "gold_tooth": {"name": "🦷 Solid Gold Tooth", "chance": 0.08},
    "neon_spray": {"name": "🎨 Neon Paint Canister", "chance": 0.13}
}

class DropView(discord.ui.View):
    def __init__(self, cash_amount, item_key=None):
        super().__init__(timeout=60.0)
        self.cash_amount = cash_amount
        self.item_key = item_key

    @discord.ui.button(label="CLAIM DROP", style=discord.ButtonStyle.green, emoji="🎁")
    async def claim_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Look up "EconomySystem" cog matching your class name
        economy_cog = interaction.client.get_cog("EconomySystem")
        if economy_cog:
            economy_cog.add_drop_reward(interaction.user.id, self.cash_amount, self.item_key)
        else:
            return await interaction.response.send_message("❌ Error: Economy system is offline.", ephemeral=True)

        for child in self.children:
            child.disabled = True

        embed = interaction.message.embeds[0]
        embed.color = discord.Color.gold()
        
        item_text = f" and a **{SPAWN_ITEMS[self.item_key]['name']}**" if self.item_key else ""
        embed.add_field(
            name="🏆 SECURED", 
            value=f"{interaction.user.mention} successfully grabbed the cache and secured **$ {self.cash_amount:,}**{item_text}!", 
            inline=False
        )
        
        await interaction.response.edit_message(embed=embed, view=self)
        self.stop()

class Spawns(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        # Configure your spawn channel ID here if you want it to target a specific channel, 
        # or leave it as None to pick a text channel dynamically.
        self.spawn_channel_id = None 
        self.spawn_loop.start()

    def cog_unload(self):
        self.spawn_loop.cancel()

    @tasks.loop(hours=2.0)  # Adjust frequency as desired
    async def spawn_loop(self):
        await self.bot.wait_until_ready()
        
        # Each server's spawns channel comes from spawn_config.json ({guild_id: channel_id}).
        # A server with no entry gets no airdrops (it used to fall back to the first
        # channel the bot could post in, which flooded #rules).
        try:
            with open("spawn_config.json", encoding="utf-8") as f:
                config = json.load(f)
        except (OSError, json.JSONDecodeError):
            config = {}
        for channel_id in config.values():
            channel = self.bot.get_channel(int(channel_id))
            if channel is not None:
                await self.drop_in(channel)

    async def drop_in(self, channel):
        cash_payout = random.randint(1000, 15000)
        
        # Determine if a bonus item drops (approx 60% chance)
        item_key = None
        if random.random() < 0.60:
            item_key = random.choice(list(SPAWN_ITEMS.keys()))

        embed = discord.Embed(
            title="📦 ✨ AIRDROP CACHE DETECTED ✨ 📦",
            description="A high-value black-market resource cache has randomly appeared in this channel!\n\n"
                        f"💵 **Cash Contents:** `${cash_payout:,}`\n"
                        + (f"🎁 **Bonus Item:** `{SPAWN_ITEMS[item_key]['name']}`\n" if item_key else "") +
                        "\n*Click the button below to claim it before someone else does!*",
            color=discord.Color.blurple()
        )
        embed.set_footer(text="Airdrop expires in 60 seconds.")

        view = DropView(cash_payout, item_key)
        try:
            await channel.send(embed=embed, view=view)
        except Exception:
            pass

    @spawn_loop.before_loop
    async def before_spawn_loop(self):
        await self.bot.wait_until_ready()

async def setup(bot):
    await bot.add_cog(Spawns(bot))