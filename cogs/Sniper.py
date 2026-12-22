import discord
from discord.ext import commands, tasks
import random
import asyncio
import os
import json

ECON_FILE = "moderation_data.json"
SNIPE_CONFIG_FILE = "snipe_config.json"

SPAWN_ITEMS = {
    "ruby_necklace": {"name": "💎 Ruby Necklace", "price": 2500},
    "gold_bar": {"name": "🪙 Solid Gold Bar", "price": 5000},
    "diamond_ring": {"name": "💍 Diamond Ring", "price": 3000},
    "silver_coin": {"name": "🥈 Ancient Silver Coin", "price": 400},
    "rolex_watch": {"name": "⌚ Luxury Gold Watch", "price": 4500},
    "platinum_chain": {"name": "⛓️ Platinum Chain", "price": 3500},
    "emerald_brooch": {"name": "🟢 Emerald Brooch", "price": 2800},
    "sapphire_gem": {"name": "🔵 Raw Sapphire", "price": 2200},
    "pearl_earrings": {"name": "🦪 Pearl Earrings", "price": 1500},
    "crypto_hardware": {"name": "💾 Cold Storage Drive", "price": 1200},
    "cyber_deck": {"name": "💻 Cyber Deck", "price": 1000},
    "neural_stim": {"name": "⚡ Neural Stim", "price": 350},
    "energy_cell": {"name": "🔋 High-Yield Energy Cell", "price": 600},
    "laser_pistol": {"name": "🔫 Compact Laser Pistol", "price": 2000},
    "smart_drone": {"name": "🛸 Recon Drone", "price": 1800},
    "hacked_badge": {"name": "🎫 Security Bypass Badge", "price": 800},
    "holo_projector": {"name": "📽️ Portable Holo-Projector", "price": 900},
    "titanium_plate": {"name": "🛡️ Titanium Armor Plate", "price": 1600},
    "silk_suit": {"name": "🧥 Tailored Silk Suit", "price": 1100},
    "designer_shades": {"name": "🕶️ Smart HUD Shades", "price": 750},
    "synthetic_whiskey": {"name": "🥃 Aged Synthetic Whiskey", "price": 300},
    "rare_vinyl": {"name": "🎶 Vintage Vinyl Record", "price": 500},
    "gold_tooth": {"name": "🦷 Solid Gold Tooth", "price": 450},
    "neon_spray": {"name": "🎨 Neon Paint Canister", "price": 250}
}

class SnipeGameView(discord.ui.View):
    def __init__(self, cash_amount, rare_item):
        super().__init__(timeout=60)
        self.cash_amount = cash_amount
        self.rare_item = rare_item
        self.current_holder = None
        self.snipers_count = 0
        self.snipe_leaders = {}

    @discord.ui.button(label="SNIPE", style=discord.ButtonStyle.danger, emoji="🔫")
    async def snipe_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        user = interaction.user
        self.snipers_count += 1
        self.snipe_leaders[user.id] = self.snipe_leaders.get(user.id, 0) + 1

        previous_holder = self.current_holder
        self.current_holder = user

        if previous_holder and previous_holder.id != user.id:
            await interaction.response.send_message(
                f"🔫 **{user.mention}** sniped **{previous_holder.mention}**!", ephemeral=False
            )
        else:
            await interaction.response.send_message(
                f"🦅 **{user.mention}** descended like a hawk on the drop!", ephemeral=False
            )

    @discord.ui.button(label="ALERT", style=discord.ButtonStyle.secondary, emoji="📢")
    async def alert_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.current_holder:
            await interaction.response.send_message("📢 No one is currently holding the drop!", ephemeral=True)
            return
        await interaction.response.send_message(
            f"📢 **ALERT!** **{self.current_holder.mention}** is currently holding the drop with **$ {self.cash_amount:,}** on the line!", ephemeral=False
        )

class Sniping(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.config = self.load_config()
        self.start_spawns.start()

    def cog_unload(self):
        self.start_spawns.cancel()

    def load_config(self):
        if os.path.exists(SNIPE_CONFIG_FILE):
            try:
                with open(SNIPE_CONFIG_FILE, "r") as f:
                    return json.load(f)
            except:
                return {}
        return {}

    def save_config(self):
        with open(SNIPE_CONFIG_FILE, "w") as f:
            json.dump(self.config, f, indent=4)

    def load_data(self):
        if os.path.exists(ECON_FILE):
            try:
                with open(ECON_FILE, "r") as f:
                    return json.load(f)
            except:
                return {}
        return {}

    def save_data(self, data):
        with open(ECON_FILE, "w") as f:
            json.dump(data, f, indent=4)

    @commands.hybrid_group(name="snipe", description="Snipe game configuration commands")
    @commands.has_permissions(administrator=True)
    async def snipe(self, ctx):
        if ctx.invoked_subcommand is None:
            await ctx.send("Usage: `/snipe config #channel`", ephemeral=True)

    @snipe.command(name="config", description="Set the channel where cash drop sniping events occur.")
    async def snipe_config(self, ctx, channel: discord.TextChannel):
        self.config[str(ctx.guild.id)] = channel.id
        self.save_config()
        await ctx.send(f"🎯 Snipe drop channel successfully configured to {channel.mention}!", ephemeral=True)

    @tasks.loop(minutes=5)
    async def start_spawns(self):
        await self.bot.wait_until_ready()

        for guild in self.bot.guilds:
            channel_id = self.config.get(str(guild.id))
            if not channel_id:
                continue
            
            target_channel = guild.get_channel(channel_id) or await guild.fetch_channel(channel_id)
            if not target_channel:
                continue

            cash_amount = random.randint(1000, 4000)
            rare_item = None
            if random.random() < 0.4:
                item_key = random.choice(list(SPAWN_ITEMS.keys()))
                rare_item = {"key": item_key, "name": SPAWN_ITEMS[item_key]["name"]}

            embed = discord.Embed(
                title="🚨 CASH DROP APPEARED! 🚨",
                description=f"💰 **${cash_amount:,}** up for grabs!\n" +
                            (f"✨ **Bonus Item:** `{rare_item['name']}`\n\n" if rare_item else "\n") +
                            "🎯 Currently claiming: **None**\n⏳ Time until claim: **1:00**\n\n"
                            "🔫 Click **SNIPE** to steal the drop!\n📢 Click **ALERT** to broadcast the current status!",
                color=discord.Color.red()
            )
            embed.set_footer(text="Snipe to steal! Active session running.")

            view = SnipeGameView(cash_amount, rare_item)
            msg = await target_channel.send(embed=embed, view=view)

            await asyncio.sleep(60)

            for child in view.children:
                child.disabled = True
            try:
                await msg.edit(view=view)
            except:
                pass

            winner = view.current_holder
            if not winner:
                await target_channel.send("❌ **GAME OVER!** The drop expired with no one claiming it.")
                continue

            data = self.load_data()
            winner_id = str(winner.id)

            if winner_id not in data:
                data[winner_id] = {
                    "cash": 500, "bank": 0,
                    "bj_wins": 0, "bj_losses": 0, "bj_pushes": 0, "bj_profit": 0,
                    "inventory": []
                }

            data[winner_id]["cash"] = data[winner_id].get("cash", 0) + cash_amount

            if rare_item:
                # Inventories are lists everywhere else; old saves may still be a "a,b" string.
                inv = data[winner_id].get("inventory") or []
                if isinstance(inv, str):
                    inv = [i.strip() for i in inv.split(",") if i.strip()]
                inv.append(rare_item['key'])
                data[winner_id]["inventory"] = inv

            self.save_data(data)

            item_msg = f" and a **{rare_item['name']}**" if rare_item else ""

            over_embed = discord.Embed(
                title="🏆 GAME OVER!",
                description=f"🎉 **{winner.mention}** claimed **$ {cash_amount:,}**{item_msg}!\n_Took down the lobby and secured the bag!_",
                color=discord.Color.gold()
            )
            over_embed.add_field(name="🔫 Total Snipes", value=str(view.snipers_count), inline=True)
            
            sorted_leaders = sorted(view.snipe_leaders.items(), key=lambda x: x[1], reverse=True)[:3]
            leader_text = ""
            for idx, (uid, count) in enumerate(sorted_leaders, 1):
                medal = "🥇" if idx == 1 else "🥈" if idx == 2 else "🥉"
                leader_text += f"{medal} <@{uid}>: **{count}** snipes\n"
            
            if leader_text:
                over_embed.add_field(name="📊 Snipe Leaders", value=leader_text, inline=False)

            await target_channel.send(embed=over_embed)

async def setup(bot):
    await bot.add_cog(Sniping(bot))