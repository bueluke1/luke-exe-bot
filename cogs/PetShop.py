import discord
from discord.ext import commands, tasks
from discord import app_commands
import json
import os
import random

ECON_FILE = "moderation_data.json"

PET_CATALOG = {
    "drone": {"name": "🛸 Recon Cyber-Drone", "price": 3000, "tier": "Common", "bonus": "Scans sub-grids for hidden cash caches.", "desc": "Scans municipal security grids for high-yield terminal breaches."},
    "hound": {"name": "🐕 K9-Unit Cyber-Hound", "price": 5000, "tier": "Common", "bonus": "Sniffs out darknet wallet drops.", "desc": "Sniffs out hidden crypto mining pools and darknet blocks."},
    "cat": {"name": "🐈 Neon Quantum Cat", "price": 8500, "tier": "Uncommon", "bonus": "Saves energy during long expeditions.", "desc": "Slips through high-yield staking pools like a digital ghost."},
    "android": {"name": "🤖 Mk-IV Combat Android", "price": 15000, "tier": "Rare", "bonus": "Dominates automated arena combat brackets.", "desc": "An elite bodyguard machine that optimizes all financial operations."},
    "spider": {"name": "🕷️ Arachnid Net-Crawler", "price": 4000, "tier": "Common", "bonus": "Finds bonus scrap materials on missions.", "desc": "Weaves web logic straight into corporate firewall backdoors."},
    "snake": {"name": "🐍 Viper Data-Serpent", "price": 6000, "tier": "Uncommon", "bonus": "Poisons rival arena opponents for extra damage.", "desc": "Strikes fast during volatile crypto market crashes."},
    "hawk": {"name": "🦅 Falcon Cyber-Sentry", "price": 7500, "tier": "Uncommon", "bonus": "High-altitude reconnaissance boost.", "desc": "Watches over long-term staking yields from high orbit."},
    "wolf": {"name": "🐺 Alpha Cyber-Wolf", "price": 9500, "tier": "Rare", "bonus": "Grants critical strike chances in combat.", "desc": "Leads pack tactics for maximum wallet dividends."},
    "fox": {"name": "🦊 Kitsune Neural-Fox", "price": 11000, "tier": "Rare", "bonus": "Bypasses security traps during expeditions.", "desc": "Bypasses multi-factor authentication with optical illusions."},
    "panther": {"name": "🐆 Shadow Stalker Panther", "price": 14000, "tier": "Rare", "bonus": "Stealth ambush bonus in the arena.", "desc": "Hunts down undervalued token listings before anyone else."},
    "dragon": {"name": "🐉 Mecha-Dragon", "price": 35000, "tier": "Legendary", "bonus": "Massive plasma fire damage & high expedition yields.", "desc": "Breathes plasma firewall code and guards massive crypto hordes."},
    "phoenix": {"name": "🦅 Quantum Phoenix", "price": 40000, "tier": "Legendary", "bonus": "Revives automatically upon defeat in arena matches.", "desc": "Resurrects dead staking portfolios into massive payouts."},
    "turtle": {"name": "🐢 Aegis Shell-Tank", "price": 4500, "tier": "Common", "bonus": "Defensive damage reduction in arena battles.", "desc": "Provides heavy encryption armor for staked assets."},
    "bunny": {"name": "🐇 Cyber-Jackrabbit", "price": 3200, "tier": "Common", "bonus": "Sprints through exploration missions twice as fast.", "desc": "Executes rapid-fire brute-force dictionary attacks."},
    "shark": {"name": "🦈 Apex Deep-Net Shark", "price": 18000, "tier": "Epic", "bonus": "High bloodlust combat multiplier.", "desc": "Swims through liquidity pools swallowing high commissions."},
    "owl": {"name": "🦉 Oracle Cyber-Owl", "price": 7000, "tier": "Uncommon", "bonus": "Increases XP gain from training simulations.", "desc": "Analyzes algorithmic security weaknesses in real-time."},
    "scorpion": {"name": "🦂 Acid-Trace Scorpion", "price": 8000, "tier": "Uncommon", "bonus": "Applies continuous damage over time in arena.", "desc": "Injects malicious smart-contract logic into market orders."},
    "rat": {"name": "🐀 Sewer Grid Scavenger", "price": 1500, "tier": "Common", "bonus": "Low maintenance cost and high item scrap recovery.", "desc": "Finds discarded data fragments in abandoned sub-networks."},
    "octopus": {"name": "🐙 Cephalopod Proxy-Node", "price": 12000, "tier": "Rare", "bonus": "Multi-tasking bonus on deep expeditions.", "desc": "Routes your connection through eight parallel proxy layers."},
    "tiger": {"name": "🐅 Cyber-Striped Tiger", "price": 16000, "tier": "Epic", "bonus": "Fierce claw strike modifier in combat.", "desc": "Dominates high-volatility token trades with raw power."},
    "bear": {"name": "🐻 Grizzly Firewall-Breaker", "price": 13000, "tier": "Rare", "bonus": "Stunning armor-crushing melee attacks.", "desc": "Smashes through hard-coded enterprise security barriers."},
    "raven": {"name": "🐦‍⬛ Signal-Jammer Raven", "price": 5500, "tier": "Uncommon", "bonus": "Camouflage evasion bonus on missions.", "desc": "Blinds local surveillance cameras while you operate."},
    "lizard": {"name": "🦎 Chameleon Hologram-Lizard", "price": 4800, "tier": "Common", "bonus": "Camouflage defense in the arena.", "desc": "Blends wallet signatures into the background noise of the blockchain."},
    "pegasus": {"name": "🐎 Aero-Grid Pegasus", "price": 25000, "tier": "Epic", "bonus": "High-speed travel cuts expedition wait times.", "desc": "Carries yields across cross-chain bridges at lightspeed."},
    "griffin": {"name": "🦅🦁 Cyber-Griffin", "price": 28000, "tier": "Epic", "bonus": "Combined aerial and ground combat dominance.", "desc": "Guards vault balances against unauthorized external scripts."},
    "unicorn": {"name": "🦄 Vaporwave Unicorn", "price": 30000, "tier": "Legendary", "bonus": "Rare holographic drops during explorations.", "desc": "Summons rare meme-coin liquidity out of thin air."},
    "kraken": {"name": "🦑 Leviathan Sub-Net Kraken", "price": 50000, "tier": "Mythic", "bonus": "Absolute supreme stats across all standalone systems.", "desc": "Controls entire subnet clusters and commands maximum dividends."},
    "beetle": {"name": "🪲 Titan Debugger Beetle", "price": 2500, "tier": "Common", "bonus": "Prevents random pet equipment malfunctions.", "desc": "Cleans up error codes and optimizes terminal execution speeds."},
    "moth": {"name": "🦋 Neon Flame-Moth", "price": 3800, "tier": "Common", "bonus": "Attracted to high-value expedition waypoints.", "desc": "Attracted to high-performing bullish green candlestick charts."},
    "ghost": {"name": "👻 Synthetic Phantom AI", "price": 60000, "tier": "Mythic", "bonus": "Phase through hazards and dodge all arena attacks.", "desc": "A sentient holographic ghost pet that bends the laws of the server matrix."}
}

class PetPaginationView(discord.ui.View):
    def __init__(self, items_per_page=6):
        super().__init__(timeout=180)
        self.items = list(PET_CATALOG.items())
        self.items_per_page = items_per_page
        self.current_page = 0
        self.max_pages = (len(self.items) - 1) // items_per_page
        self.update_buttons()

    def update_buttons(self):
        self.prev_page.disabled = self.current_page == 0
        self.next_page.disabled = self.current_page >= self.max_pages

    def create_embed(self):
        start = self.current_page * self.items_per_page
        end = start + self.items_per_page
        page_items = self.items[start:end]

        embed = discord.Embed(
            title=f"🐾 LUKE.exe Cyber-Pet Exchange (Page {self.current_page + 1}/{self.max_pages + 1})",
            description="Explore 30 standalone cybernetic companions! Use `/pet adopt [key]` to purchase.",
            color=discord.Color.magenta()
        )

        for key, info in page_items:
            embed.add_field(
                name=f"{info['name']} (`{key}`) — `$ {info['price']:,}`",
                value=f"> **Tier:** `{info['tier']}` | **Perk:** {info['bonus']}\n> *{info['desc']}*",
                inline=False
            )
        embed.set_footer(text="Manage your pet using /pet stats, /pet feed, /pet explore, etc.!")
        return embed

    @discord.ui.button(label="◀ Previous", style=discord.ButtonStyle.primary)
    async def prev_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.current_page > 0:
            self.current_page -= 1
            self.update_buttons()
            await interaction.response.edit_message(embed=self.create_embed(), view=self)

    @discord.ui.button(label="Next ▶", style=discord.ButtonStyle.primary)
    async def next_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.current_page < self.max_pages:
            self.current_page += 1
            self.update_buttons()
            await interaction.response.edit_message(embed=self.create_embed(), view=self)

class PetShop(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.pet_decay_loop.start()

    def cog_unload(self):
        self.pet_decay_loop.cancel()

    def load_data(self):
        if os.path.exists(ECON_FILE):
            try:
                with open(ECON_FILE, "r") as f:
                    return json.load(f)
            except json.JSONDecodeError:
                return {}
        return {}

    def save_data(self, data):
        with open(ECON_FILE, "w") as f:
            json.dump(data, f, indent=4)

    @tasks.loop(hours=4)
    async def pet_decay_loop(self):
        data = self.load_data()
        updated = False
        for uid, udata in data.items():
            if uid.startswith("_") or not isinstance(udata, dict):
                continue
            if "pet" in udata and udata["pet"] is not None:
                pet = udata["pet"]
                pet["hunger"] = max(0, pet.get("hunger", 100) - 15)
                updated = True
        if updated:
            self.save_data(data)

    @pet_decay_loop.before_loop
    async def before_pet_decay(self):
        await self.bot.wait_until_ready()

    # Parent group command: /pet
    pet_group = app_commands.Group(name="pet", description="Manage your cybernetic pet companions")

    @pet_group.command(name="shop", description="Browse the multi-page catalog of 30 standalone cyber pets")
    async def pet_shop(self, interaction: discord.Interaction):
        view = PetPaginationView(items_per_page=6)
        await interaction.response.send_message(embed=view.create_embed(), view=view, ephemeral=False)

    @pet_group.command(name="adopt", description="Adopt a cybernetic pet using its code key")
    @app_commands.describe(pet_key="Shorthand code key from the shop catalog (e.g. drone, dragon, ghost)", pet_name="Give your companion a custom name")
    async def pet_adopt(self, interaction: discord.Interaction, pet_key: str, pet_name: str):
        pet_key = pet_key.lower()
        if pet_key not in PET_CATALOG:
            await interaction.response.send_message("❌ Invalid pet key! Check `/pet shop` for valid catalog keys.", ephemeral=True)
            return

        data = self.load_data()
        uid = str(interaction.user.id)
        if uid not in data:
            data[uid] = {"cash": 500, "bank": 0}

        current_pet = data[uid].get("pet")
        if current_pet is not None:
            await interaction.response.send_message(f"❌ You already own **{current_pet['name']}**! Release it first using `/pet release`.", ephemeral=True)
            return

        price = PET_CATALOG[pet_key]["price"]
        wallet = data[uid].get("cash", 0)

        if wallet < price:
            await interaction.response.send_message(f"❌ You need `$ {price:,}` in wallet cash to adopt this pet (You have `$ {wallet:,}`).", ephemeral=True)
            return

        data[uid]["cash"] -= price
        data[uid]["pet"] = {
            "type": pet_key,
            "name": pet_name,
            "level": 1,
            "exp": 0,
            "hunger": 100
        }
        self.save_data(data)

        info = PET_CATALOG[pet_key]
        embed = discord.Embed(
            title="🎉 Successful Adoption!",
            description=f"You successfully adopted **{pet_name}** the {info['name']}!\n🏷️ **Tier:** `{info['tier']}` | 💰 **Cost:** `$ {price:,}` credits.\n\nUse `/pet stats` to view active status.",
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed)

    @pet_group.command(name="stats", description="View your active cyber-pet's status, level, and stats")
    async def pet_stats(self, interaction: discord.Interaction):
        data = self.load_data()
        uid = str(interaction.user.id)
        pet = data.get(uid, {}).get("pet")

        if not pet:
            await interaction.response.send_message("❌ You don't own a pet yet! Use `/pet shop` to browse available companions.", ephemeral=True)
            return

        info = PET_CATALOG[pet["type"]]
        hunger_bar = "🟢" if pet["hunger"] > 60 else "🟡" if pet["hunger"] > 25 else "🔴 **STARVING!**"

        embed = discord.Embed(title=f"🐾 Companion Dashboard — {pet['name']}", color=discord.Color.blurple())
        embed.add_field(name="Model", value=info["name"], inline=True)
        embed.add_field(name="Tier", value=f"`{info['tier']}`", inline=True)
        embed.add_field(name="Level & EXP", value=f"Level **{pet['level']}** *({pet['exp']}/100 XP)*", inline=True)
        embed.add_field(name="Energy / Hunger", value=f"{hunger_bar} `{pet['hunger']}/100%`", inline=True)
        embed.add_field(name="Standalone Perk", value=info["bonus"], inline=False)
        embed.set_footer(text="Use /pet explore, /pet arena, /pet train, or /pet feed!")

        await interaction.response.send_message(embed=embed)

    @pet_group.command(name="explore", description="Send your cyber pet on a solo grid expedition for cash and XP")
    async def pet_explore(self, interaction: discord.Interaction):
        data = self.load_data()
        uid = str(interaction.user.id)
        pet = data.get(uid, {}).get("pet")

        if not pet:
            await interaction.response.send_message("❌ You don't own a pet to send on expeditions!", ephemeral=True)
            return
        if pet["hunger"] < 30:
            await interaction.response.send_message(f"❌ **{pet['name']}** is too exhausted! Feed your pet first using `/pet feed`.", ephemeral=True)
            return

        pet["hunger"] = max(0, pet["hunger"] - 25)
        
        base_cash = random.randint(300, 900)
        base_exp = random.randint(35, 65)
        multiplier = 1 + (pet["level"] * 0.1)
        
        found_cash = int(base_cash * multiplier)
        found_exp = int(base_exp * multiplier)

        pet["exp"] += found_exp
        leveled_up = False
        while pet["exp"] >= 100:
            pet["exp"] -= 100
            pet["level"] += 1
            leveled_up = True

        data[uid]["cash"] = data[uid].get("cash", 0) + found_cash
        data[uid]["pet"] = pet
        self.save_data(data)

        embed = discord.Embed(
            title="🗺️ Cyber Expedition Complete",
            description=f"🌐 **{pet['name']}** successfully scouted the neon sub-grids!\n💰 **Recovered Loot:** `$ {found_cash:,}` credits added to wallet.\n📈 **Experience:** `+{found_exp} XP`",
            color=discord.Color.teal()
        )
        if leveled_up:
            embed.add_field(name="🎉 LEVEL UP!", value=f"{pet['name']} advanced to **Level {pet['level']}**!", inline=False)
            
        await interaction.response.send_message(embed=embed)

    @pet_group.command(name="arena", description="Enter your cyber pet into the automated combat arena for cash prizes")
    async def pet_arena(self, interaction: discord.Interaction):
        data = self.load_data()
        uid = str(interaction.user.id)
        pet = data.get(uid, {}).get("pet")

        if not pet:
            await interaction.response.send_message("❌ You need a pet to enter the combat arena!", ephemeral=True)
            return
        if pet["hunger"] < 40:
            await interaction.response.send_message(f"❌ **{pet['name']}** is too weak to fight! Feed it using `/pet feed` first.", ephemeral=True)
            return

        pet["hunger"] = max(0, pet["hunger"] - 35)
        
        win_chance = min(0.85, 0.45 + (pet["level"] * 0.04))
        won_match = random.random() < win_chance

        if won_match:
            prize = random.randint(800, 2000) * pet["level"]
            exp_gain = random.randint(50, 80)
            pet["exp"] += exp_gain
            
            while pet["exp"] >= 100:
                pet["exp"] -= 100
                pet["level"] += 1

            data[uid]["cash"] = data[uid].get("cash", 0) + prize
            data[uid]["pet"] = pet
            self.save_data(data)

            embed = discord.Embed(
                title="🏆 Arena Victory!",
                description=f"⚔️ **{pet['name']}** completely dominated the combat bracket and wiped out the opponent AI!\n💰 **Prize Money:** `$ {prize:,}` credits.\n📈 **XP Gained:** `+{exp_gain} XP`",
                color=discord.Color.green()
            )
            await interaction.response.send_message(embed=embed)
        else:
            loss_penalty = random.randint(150, 400)
            data[uid]["cash"] = max(0, data[uid].get("cash", 0) - loss_penalty)
            data[uid]["pet"] = pet
            self.save_data(data)

            embed = discord.Embed(
                title="💥 Arena Defeat",
                description=f"🛡️ **{pet['name']}** took heavy damage in the arena and had to retreat.\n💸 **Repair Fees:** Lost `$ {loss_penalty:,}` credits.",
                color=discord.Color.red()
            )
            await interaction.response.send_message(embed=embed)

    @pet_group.command(name="feed", description="Feed your pet to restore its energy and hunger levels")
    async def pet_feed(self, interaction: discord.Interaction):
        data = self.load_data()
        uid = str(interaction.user.id)
        pet = data.get(uid, {}).get("pet")

        if not pet:
            await interaction.response.send_message("❌ You don't own a pet!", ephemeral=True)
            return

        if pet["hunger"] >= 100:
            await interaction.response.send_message(f"❌ **{pet['name']}** is already fully fed!", ephemeral=True)
            return

        feed_cost = 250
        wallet = data[uid].get("cash", 0)
        if wallet < feed_cost:
            await interaction.response.send_message(f"❌ You need `$ {feed_cost}` in wallet cash to buy nutrient fuel packs.", ephemeral=True)
            return

        data[uid]["cash"] -= feed_cost
        pet["hunger"] = min(100, pet["hunger"] + 45)
        data[uid]["pet"] = pet
        self.save_data(data)

        await interaction.response.send_message(f"🔋 Successfully refueled **{pet['name']}**! Hunger restored to `{pet['hunger']}%`. (Cost: `$ {feed_cost}`)", ephemeral=True)

    @pet_group.command(name="train", description="Run simulations to train your pet and gain EXP")
    async def pet_train(self, interaction: discord.Interaction):
        data = self.load_data()
        uid = str(interaction.user.id)
        pet = data.get(uid, {}).get("pet")

        if not pet:
            await interaction.response.send_message("❌ You don't own a pet!", ephemeral=True)
            return

        if pet["hunger"] < 20:
            await interaction.response.send_message(f"❌ **{pet['name']}** is too hungry to train! Feed your pet first.", ephemeral=True)
            return

        exp_gain = random.randint(30, 50)
        pet["exp"] += exp_gain
        pet["hunger"] = max(0, pet["hunger"] - 10)

        leveled_up = False
        while pet["exp"] >= 100:
            pet["exp"] -= 100
            pet["level"] += 1
            leveled_up = True

        data[uid]["pet"] = pet
        self.save_data(data)

        msg = f"🎯 Ran diagnostic simulations with **{pet['name']}**. Gained `+{exp_gain} XP`!"
        if leveled_up:
            msg += f"\n🎉 **LEVEL UP!** {pet['name']} advanced to **Level {pet['level']}**!"

        await interaction.response.send_message(msg)

    @pet_group.command(name="release", description="Release your cyber-pet back into the wild")
    async def pet_release(self, interaction: discord.Interaction):
        data = self.load_data()
        uid = str(interaction.user.id)
        pet = data.get(uid, {}).get("pet")

        if not pet:
            await interaction.response.send_message("❌ You don't own a pet to release!", ephemeral=True)
            return

        data[uid]["pet"] = None
        self.save_data(data)
        await interaction.response.send_message(f"👋 You released **{pet['name']}** back into the digital grid.", ephemeral=True)

async def setup(bot):
    await bot.add_cog(PetShop(bot))