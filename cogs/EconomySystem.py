import discord
from discord.ext import commands
from discord import app_commands
import json
import os
import random
from datetime import datetime

ECON_FILE = "moderation_data.json"
OWNER_ID = int(os.getenv("OWNER_ID") or 0)  # your Discord user ID, set in .env
VIP_ROLE_ID = int(os.getenv("VIP_ROLE_ID") or 0)  # set in .env

# Upgraded 20-Item Shop Catalog with Emojis & Styling
SHOP_ITEMS = {
    1: {"name": "💎 V.I.P Role Pass", "desc": "Grants the VIP role and instant access to the VIP lounge.", "price": 5000},
    2: {"name": "🎨 Custom Color", "desc": "Unlocks custom name color perks via /shop use.", "price": 2500},
    3: {"name": "⚡ Double XP Pass", "desc": "Doubles XP gains for your next 50 messages sent.", "price": 1500},
    4: {"name": "🪙 Lucky Coin", "desc": "Slightly increases your coinflip and gamble win rates.", "price": 3000},
    5: {"name": "🛡️ Shield Token", "desc": "Protects your wallet from being robbed one time.", "price": 2000},
    6: {"name": "📦 Mystery Box", "desc": "Contains a random cash payout between $100 and $10,000.", "price": 1000},
    7: {"name": "🏷️ Name Change Token", "desc": "Allows you to bypass server nickname cooldowns.", "price": 1200},
    8: {"name": "☕ Coffee Mug", "desc": "A warm digital brew to boost your morning energy.", "price": 250},
    9: {"name": "🗝️ Golden Key", "desc": "Unlocks hidden secret commands tucked away in the bot.", "price": 10000},
    10: {"name": "🎟️ Lottery Ticket", "desc": "Enters you into the weekly automated server jackpot.", "price": 500},
    11: {"name": "💻 Cyber Deck", "desc": "An elite hacker aesthetic item to flex in your inventory.", "price": 4500},
    12: {"name": "⚡ Energy Drink", "desc": "Speeds up your daily claim cooldown timer by 2 hours.", "price": 800},
    13: {"name": "💍 Diamond Ring", "desc": "Show off your immense elite wealth to other members.", "price": 25000},
    14: {"name": "🚨 Security Badge", "desc": "Lowers successful robbery success rates against you by 50%.", "price": 6000},
    15: {"name": "🚗 VIP Parking Pass", "desc": "A pure cosmetic flex item for top server earners.", "price": 3500},
    16: {"name": "💳 Fake ID", "desc": "Lets you trick the system during specific mini-game events.", "price": 1800},
    17: {"name": "💊 Matrix Pill", "desc": "A red pill that completely scrambles your profile layout style.", "price": 7500},
    18: {"name": "🦅 Phoenix Feather", "desc": "Revives you from a bankruptcy hit back up with $500 cash.", "price": 12000},
    19: {"name": "👑 Server Crown", "desc": "An ultra-rare elite collectible badge displayed proudly.", "price": 50000},
    20: {"name": "⚡ Developer Pass", "desc": "A legendary souvenir token of ultimate server status.", "price": 100000},
}

class ShopPaginationView(discord.ui.View):
    def __init__(self, interaction_user):
        super().__init__(timeout=120)
        self.interaction_user = interaction_user
        self.current_page = 1
        self.update_buttons()

    def update_buttons(self):
        self.prev_button.disabled = self.current_page == 1
        self.next_button.disabled = self.current_page == 2

    def create_embed(self):
        if self.current_page == 1:
            embed = discord.Embed(
                title="🛒 ✨ SERVER MARKETPLACE (Page 1/2) ✨",
                description="Use `/shop buy <item_id>` to purchase items.",
                color=discord.Color.blurple()
            )
            for i in range(1, 11):
                item = SHOP_ITEMS[i]
                embed.add_field(name=f"#{i} — {item['name']} `(${item['price']:,})`", value=item['desc'], inline=False)
        else:
            embed = discord.Embed(
                title="🛒 ✨ SERVER MARKETPLACE (Page 2/2) ✨",
                description="Use `/shop buy <item_id>` to purchase items.",
                color=discord.Color.blurple()
            )
            for i in range(11, 21):
                item = SHOP_ITEMS[i]
                embed.add_field(name=f"#{i} — {item['name']} `(${item['price']:,})`", value=item['desc'], inline=False)
        return embed

    @discord.ui.button(label="Previous", style=discord.ButtonStyle.secondary, emoji="⬅️")
    async def prev_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.interaction_user.id:
            return await interaction.response.send_message("❌ You cannot control this shop menu.", ephemeral=True)
        
        if self.current_page > 1:
            self.current_page -= 1
            self.update_buttons()
            await interaction.response.edit_message(embed=self.create_embed(), view=self)

    @discord.ui.button(label="Next", style=discord.ButtonStyle.secondary, emoji="➡️")
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.interaction_user.id:
            return await interaction.response.send_message("❌ You cannot control this shop menu.", ephemeral=True)
        
        if self.current_page < 2:
            self.current_page += 1
            self.update_buttons()
            await interaction.response.edit_message(embed=self.create_embed(), view=self)


# Loot from snipe drops, crime and bounties. Sells for full value.
LOOT_ITEMS = {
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


def item_label(item):
    """Show loot keys like gold_bar as their nice name."""
    return LOOT_ITEMS[item]["name"] if item in LOOT_ITEMS else item


class TradeView(discord.ui.View):
    def __init__(self, cog, sender, receiver, offer_cash, offer_item, request_cash, request_item):
        super().__init__(timeout=60)
        self.cog = cog
        self.sender = sender
        self.receiver = receiver
        self.offer_cash = offer_cash
        self.offer_item = offer_item
        self.request_cash = request_cash
        self.request_item = request_item

    @discord.ui.button(label="Accept Trade", style=discord.ButtonStyle.green, emoji="✅")
    async def accept_trade(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.receiver.id:
            return await interaction.response.send_message("❌ This trade offer is not for you!", ephemeral=True)

        sender_data = self.cog.get_user(self.sender.id)
        receiver_data = self.cog.get_user(self.receiver.id)

        if sender_data["cash"] < self.offer_cash:
            return await interaction.response.send_message(f"❌ Trade failed! {self.sender.mention} no longer has enough cash.", ephemeral=True)
        if receiver_data["cash"] < self.request_cash:
            return await interaction.response.send_message("❌ Trade failed! You do not have enough cash to complete this trade.", ephemeral=True)
        if self.offer_item and self.offer_item not in sender_data["inventory"]:
            return await interaction.response.send_message(f"❌ Trade failed! {self.sender.mention} no longer has the item.", ephemeral=True)
        if self.request_item and self.request_item not in receiver_data["inventory"]:
            return await interaction.response.send_message("❌ Trade failed! You no longer possess the requested item.", ephemeral=True)

        sender_data["cash"] -= self.offer_cash
        receiver_data["cash"] += self.offer_cash

        receiver_data["cash"] -= self.request_cash
        sender_data["cash"] += self.request_cash

        if self.offer_item:
            sender_data["inventory"].remove(self.offer_item)
            receiver_data["inventory"].append(self.offer_item)

        if self.request_item:
            receiver_data["inventory"].remove(self.request_item)
            sender_data["inventory"].append(self.request_item)

        data = self.cog.load_data()
        data[str(self.sender.id)] = sender_data
        data[str(self.receiver.id)] = receiver_data
        self.cog.save_data(data)

        for child in self.children:
            child.disabled = True

        await interaction.response.edit_message(content=f"🤝 **Trade Completed Successfully between {self.sender.mention} and {self.receiver.mention}!**", view=self)

    @discord.ui.button(label="Decline Trade", style=discord.ButtonStyle.red, emoji="✖️")
    async def decline_trade(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.receiver.id and interaction.user.id != self.sender.id:
            return await interaction.response.send_message("❌ You cannot interact with this trade offer.", ephemeral=True)

        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(content="❌ **Trade cancelled or declined.**", view=self)


class BankCustomModal(discord.ui.Modal):
    def __init__(self, cog, action_type, atm_view):
        super().__init__(title=f"ATM — {'Deposit' if action_type == 'deposit' else 'Withdraw'} Custom Amount")
        self.cog = cog
        self.action_type = action_type
        self.atm_view = atm_view

        self.amount_input = discord.ui.TextInput(
            label="Amount (Enter number or 'all')",
            placeholder="e.g. 5000 or all",
            required=True,
            max_length=20
        )
        self.add_item(self.amount_input)

    async def on_submit(self, interaction: discord.Interaction):
        val = self.amount_input.value.strip().lower()
        user_data = self.cog.get_user(interaction.user.id)
        data = self.cog.load_data()
        uid = str(interaction.user.id)

        if self.action_type == "deposit":
            cash = user_data.get("cash", 0)
            if val == "all":
                amt = cash
            else:
                try:
                    amt = int(val)
                except ValueError:
                    return await interaction.response.send_message("❌ Please enter a valid number or 'all'.", ephemeral=True)
            
            if amt <= 0 or amt > cash:
                return await interaction.response.send_message(f"❌ Invalid amount. You have **${cash:,}** in your wallet.", ephemeral=True)
            
            user_data["cash"] -= amt
            user_data["bank"] = user_data.get("bank", 0) + amt
            data[uid] = user_data
            self.cog.save_data(data)
            feedback = f"🏦 Successfully deposited **${amt:,}** into your bank vault."
        else:
            bank = user_data.get("bank", 0)
            if val == "all":
                amt = bank
            else:
                try:
                    amt = int(val)
                except ValueError:
                    return await interaction.response.send_message("❌ Please enter a valid number or 'all'.", ephemeral=True)
            
            if amt <= 0 or amt > bank:
                return await interaction.response.send_message(f"❌ Invalid amount. You have **${bank:,}** in your bank.", ephemeral=True)
            
            user_data["bank"] -= amt
            user_data["cash"] = user_data.get("cash", 0) + amt
            data[uid] = user_data
            self.cog.save_data(data)
            feedback = f"💸 Successfully withdrew **${amt:,}** from your bank vault."

        await interaction.response.edit_message(content=feedback, embed=self.atm_view.create_embed(user_data), view=self.atm_view)


class BankATMView(discord.ui.View):
    def __init__(self, cog, interaction_user):
        super().__init__(timeout=180)
        self.cog = cog
        self.interaction_user = interaction_user

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.interaction_user.id:
            await interaction.response.send_message("❌ You cannot operate someone else's ATM session.", ephemeral=True)
            return False
        return True

    def create_embed(self, user_data):
        cash = user_data.get("cash", 0)
        bank = user_data.get("bank", 0)
        net_worth = cash + bank
        
        embed = discord.Embed(
            title="🏧 Nexus Central Bank — Interactive ATM",
            description="Use the buttons below to manage your deposits, withdrawals, and bank interest.",
            color=discord.Color.dark_embed()
        )
        embed.add_field(name="💵 Wallet Cash", value=f"${cash:,}", inline=True)
        embed.add_field(name="🏦 Bank Vault", value=f"${bank:,}", inline=True)
        embed.add_field(name="💎 Total Net Worth", value=f"${net_worth:,}", inline=True)
        embed.set_footer(text=f"ATM Session for {self.interaction_user.display_name}")
        return embed

    # --- ROW 0: DEPOSIT PRESETS ---
    @discord.ui.button(label="Deposit $1K", style=discord.ButtonStyle.secondary, emoji="📥", row=0)
    async def deposit_1k(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.process_transaction(interaction, "deposit", 1000)

    @discord.ui.button(label="Deposit $10K", style=discord.ButtonStyle.secondary, emoji="📥", row=0)
    async def deposit_10k(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.process_transaction(interaction, "deposit", 10000)

    @discord.ui.button(label="Deposit All", style=discord.ButtonStyle.success, emoji="💰", row=0)
    async def deposit_all(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.process_transaction(interaction, "deposit", "all")

    # --- ROW 1: WITHDRAW PRESETS ---
    @discord.ui.button(label="Withdraw $1K", style=discord.ButtonStyle.secondary, emoji="📤", row=1)
    async def withdraw_1k(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.process_transaction(interaction, "withdraw", 1000)

    @discord.ui.button(label="Withdraw $10K", style=discord.ButtonStyle.secondary, emoji="📤", row=1)
    async def withdraw_10k(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.process_transaction(interaction, "withdraw", 10000)

    @discord.ui.button(label="Withdraw All", style=discord.ButtonStyle.danger, emoji="💸", row=1)
    async def withdraw_all(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.process_transaction(interaction, "withdraw", "all")

    # --- ROW 2: CUSTOM & UTILITIES ---
    @discord.ui.button(label="Custom Deposit", style=discord.ButtonStyle.primary, emoji="✏️", row=2)
    async def custom_deposit(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(BankCustomModal(self.cog, "deposit", self))

    @discord.ui.button(label="Custom Withdraw", style=discord.ButtonStyle.primary, emoji="✏️", row=2)
    async def custom_withdraw(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(BankCustomModal(self.cog, "withdraw", self))

    @discord.ui.button(label="Claim Interest", style=discord.ButtonStyle.success, emoji="📈", row=2)
    async def claim_interest(self, interaction: discord.Interaction, button: discord.ui.Button):
        msg = await self.cog.do_interest_claim(self.interaction_user.id)
        user_data = self.cog.get_user(self.interaction_user.id)
        await interaction.response.edit_message(content=msg, embed=self.create_embed(user_data), view=self)

    async def process_transaction(self, interaction: discord.Interaction, action: str, amount_val):
        user_data = self.cog.get_user(self.interaction_user.id)
        data = self.cog.load_data()
        uid = str(self.interaction_user.id)

        if action == "deposit":
            cash = user_data.get("cash", 0)
            if cash <= 0:
                return await interaction.response.send_message("❌ You don't have any cash in your wallet!", ephemeral=True)
            dep_amt = cash if amount_val == "all" else int(amount_val)
            if dep_amt <= 0 or dep_amt > cash:
                return await interaction.response.send_message(f"❌ Invalid amount. You have **${cash:,}** in your wallet.", ephemeral=True)
            
            user_data["cash"] -= dep_amt
            user_data["bank"] = user_data.get("bank", 0) + dep_amt
            data[uid] = user_data
            self.cog.save_data(data)
            feedback = f"🏦 Deposited **${dep_amt:,}** into your bank vault."
        else:
            bank = user_data.get("bank", 0)
            if bank <= 0:
                return await interaction.response.send_message("❌ Your bank vault is empty!", ephemeral=True)
            wit_amt = bank if amount_val == "all" else int(amount_val)
            if wit_amt <= 0 or wit_amt > bank:
                return await interaction.response.send_message(f"❌ Invalid amount. You have **${bank:,}** in your bank.", ephemeral=True)
            
            user_data["bank"] -= wit_amt
            user_data["cash"] = user_data.get("cash", 0) + wit_amt
            data[uid] = user_data
            self.cog.save_data(data)
            feedback = f"💸 Withdrew **${wit_amt:,}** from your bank vault."

        await interaction.response.edit_message(content=feedback, embed=self.create_embed(user_data), view=self)


class EconomySystem(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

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

    def get_user(self, user_id):
        data = self.load_data()
        user_id = str(user_id)
        if user_id not in data:
            data[user_id] = {
                "cash": 500,
                "bank": 0,
                "bj_wins": 0,
                "bj_losses": 0,
                "bj_pushes": 0,
                "bj_profit": 0,
                "inventory": [],
                "last_daily": 0,
                "last_interest": 0,
                "last_work": 0,
                "last_crime": 0,
                "xp": 0,
                "level": 1,
                "double_xp_charges": 0,
                "background": "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?q=80&w=1000&auto=format&fit=crop",
                "bar_color": "#5865F2",
                "text_color": "white"
            }
            self.save_data(data)
        
        user_data = data[user_id]
        defaults = {
            "cash": 500, "bank": 0, "bj_wins": 0, "bj_losses": 0, 
            "bj_pushes": 0, "bj_profit": 0, "inventory": [], "last_daily": 0,
            "last_interest": 0, "last_work": 0, "last_crime": 0, "xp": 0, "level": 1, "double_xp_charges": 0,
            "background": "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?q=80&w=1000&auto=format&fit=crop",
            "bar_color": "#5865F2", "text_color": "white"
        }
        updated = False
        for k, v in defaults.items():
            if k not in user_data:
                user_data[k] = v
                updated = True

        if isinstance(user_data["inventory"], str):
            # Repairs old "a,b" strings, including ones mangled into "['a'],b" by the old snipe drop.
            parts = user_data["inventory"].replace("[", "").replace("]", "").split(",")
            user_data["inventory"] = [p.strip().strip("'\" ") for p in parts if p.strip().strip("'\" ")]
            updated = True

        if updated:
            self.save_data(data)
            
        return user_data

    async def do_interest_claim(self, user_id):
        user_data = self.get_user(user_id)
        now = datetime.now().timestamp()
        cooldown = 86400

        if now - user_data.get("last_interest", 0) < cooldown:
            remaining = int(cooldown - (now - user_data["last_interest"]))
            hours = remaining // 3600
            minutes = (remaining % 3600) // 60
            return f"⏱️ Come back in **{hours}h {minutes}m** to collect interest again."

        bank_balance = user_data.get("bank", 0)
        if bank_balance <= 0:
            return "❌ You need money in your bank vault to earn daily interest!"

        interest_earned = max(1, int(bank_balance * 0.02))
        user_data["bank"] += interest_earned
        user_data["last_interest"] = now

        data = self.load_data()
        data[str(user_id)] = user_data
        self.save_data(data)
        return f"📈 Daily Interest Collected! Earned **2%** (**${interest_earned:,}**)."

    # ADDED: Method to handle item and cash rewards from spawn drops
    def add_drop_reward(self, user_id, cash_amount, item_key=None):
        user_data = self.get_user(user_id)
        user_data["cash"] += cash_amount
        
        if item_key:
            spawn_items_map = {
                "ruby_necklace": "💎 Ruby Necklace",
                "gold_bar": "🪙 Solid Gold Bar",
                "diamond_ring": "💍 Diamond Ring",
                "silver_coin": "🥈 Ancient Silver Coin",
                "rolex_watch": "⌚ Luxury Gold Watch",
                "platinum_chain": "⛓️ Platinum Chain",
                "emerald_brooch": "🟢 Emerald Brooch",
                "sapphire_gem": "🔵 Raw Sapphire",
                "pearl_earrings": "🦪 Pearl Earrings",
                "crypto_hardware": "💾 Cold Storage Drive",
                "cyber_deck": "💻 Cyber Deck",
                "neural_stim": "⚡ Neural Stim",
                "energy_cell": "🔋 High-Yield Energy Cell",
                "laser_pistol": "🔫 Compact Laser Pistol",
                "smart_drone": "🛸 Recon Drone",
                "hacked_badge": "🎫 Security Bypass Badge",
                "holo_projector": "📽 Portable Holo-Projector",
                "titanium_plate": "🛡️ Titanium Armor Plate",
                "silk_suit": "🧥 Tailored Silk Suit",
                "designer_shades": "🕶️ Smart HUD Shades",
                "synthetic_whiskey": "🥃 Aged Synthetic Whiskey",
                "rare_vinyl": "🎶 Vintage Vinyl Record",
                "gold_tooth": "🦷 Solid Gold Tooth",
                "neon_spray": "🎨 Neon Paint Canister"
            }
            item_name = spawn_items_map.get(item_key, item_key)
            if isinstance(user_data["inventory"], str):
                user_data["inventory"] = [user_data["inventory"]] if user_data["inventory"] else []
            user_data["inventory"].append(item_name)

        data = self.load_data()
        data[str(user_id)] = user_data
        self.save_data(data)

    econ = app_commands.Group(name="econ", description="Server economy, banking, and wealth management system")
    admin = app_commands.Group(name="admin", parent=econ, description="Developer controls for economy adjustments")
    shop = app_commands.Group(name="shop", description="Browse and purchase items from the server shop")

    @econ.command(name="balance", description="Open your interactive ATM terminal or check another user's balance")
    @app_commands.describe(member="Member to check balance for")
    async def econ_balance(self, interaction: discord.Interaction, member: discord.Member = None):
        target = member or interaction.user
        
        # If checking someone else, show standard card. If checking yourself, open the full ATM view!
        if member and member.id != interaction.user.id:
            user_data = self.get_user(target.id)
            embed = discord.Embed(title=f"💳 {target.display_name}'s Balance", color=discord.Color.gold())
            embed.add_field(name="💵 Cash", value=f"${user_data['cash']:,}", inline=True)
            embed.add_field(name="🏦 Bank", value=f"${user_data['bank']:,}", inline=True)
            embed.set_thumbnail(url=target.display_avatar.url)
            return await interaction.response.send_message(embed=embed)

        user_data = self.get_user(interaction.user.id)
        view = BankATMView(self, interaction.user)
        await interaction.response.send_message(embed=view.create_embed(user_data), view=view, ephemeral=True)

    @econ.command(name="deposit", description="Quickly deposit cash or open the interactive ATM menu")
    @app_commands.describe(amount="Optional: Amount to deposit or type 'all'")
    async def econ_deposit(self, interaction: discord.Interaction, amount: str = None):
        user_data = self.get_user(interaction.user.id)
        
        if not amount:
            view = BankATMView(self, interaction.user)
            return await interaction.response.send_message(embed=view.create_embed(user_data), view=view, ephemeral=True)

        cash = user_data.get("cash", 0)
        if cash <= 0:
            return await interaction.response.send_message("❌ You don't have any cash in your wallet to deposit!", ephemeral=True)

        if amount.lower() == "all":
            deposit_amount = cash
        else:
            try:
                deposit_amount = int(amount)
            except ValueError:
                return await interaction.response.send_message("❌ Please specify a valid number or 'all'.", ephemeral=True)

        if deposit_amount <= 0 or deposit_amount > cash:
            return await interaction.response.send_message(f"❌ Invalid amount. You have **${cash:,}** in your wallet.", ephemeral=True)

        user_data["cash"] -= deposit_amount
        user_data["bank"] = user_data.get("bank", 0) + deposit_amount

        data = self.load_data()
        data[str(interaction.user.id)] = user_data
        self.save_data(data)

        await interaction.response.send_message(
            f"🏦 Deposited **${deposit_amount:,}** into your bank vault.\n"
            f"• Wallet: **${user_data['cash']:,}** | Bank: **${user_data['bank']:,}**",
            ephemeral=True
        )

    @econ.command(name="withdraw", description="Quickly withdraw cash or open the interactive ATM menu")
    @app_commands.describe(amount="Optional: Amount to withdraw or type 'all'")
    async def econ_withdraw(self, interaction: discord.Interaction, amount: str = None):
        user_data = self.get_user(interaction.user.id)
        
        if not amount:
            view = BankATMView(self, interaction.user)
            return await interaction.response.send_message(embed=view.create_embed(user_data), view=view, ephemeral=True)

        bank = user_data.get("bank", 0)
        if bank <= 0:
            return await interaction.response.send_message("❌ Your bank vault is empty!", ephemeral=True)

        if amount.lower() == "all":
            withdraw_amount = bank
        else:
            try:
                withdraw_amount = int(amount)
            except ValueError:
                return await interaction.response.send_message("❌ Please specify a valid number or 'all'.", ephemeral=True)

        if withdraw_amount <= 0 or withdraw_amount > bank:
            return await interaction.response.send_message(f"❌ Invalid amount. You have **${bank:,}** in your bank.", ephemeral=True)

        user_data["bank"] -= withdraw_amount
        user_data["cash"] = user_data.get("cash", 0) + withdraw_amount

        data = self.load_data()
        data[str(interaction.user.id)] = user_data
        self.save_data(data)

        await interaction.response.send_message(
            f"💸 Withdrew **${withdraw_amount:,}** from your bank.\n"
            f"• Wallet: **${user_data['cash']:,}** | Bank: **${user_data['bank']:,}**",
            ephemeral=True
        )

    @econ.command(name="atm", description="Open the interactive ATM terminal window")
    async def econ_atm(self, interaction: discord.Interaction):
        user_data = self.get_user(interaction.user.id)
        view = BankATMView(self, interaction.user)
        await interaction.response.send_message(embed=view.create_embed(user_data), view=view, ephemeral=True)

    @econ.command(name="interest", description="Collect your daily bank interest reward")
    async def econ_interest(self, interaction: discord.Interaction):
        msg = await self.do_interest_claim(interaction.user.id)
        await interaction.response.send_message(msg, ephemeral=True)

    @econ.command(name="work", description="Work a shift to earn cash wages (1-hour cooldown)")
    async def econ_work(self, interaction: discord.Interaction):
        user_data = self.get_user(interaction.user.id)
        now = datetime.now().timestamp()
        cooldown = 3600

        if now - user_data.get("last_work", 0) < cooldown:
            remaining = int(cooldown - (now - user_data["last_work"]))
            mins = remaining // 60
            return await interaction.response.send_message(f"⏱️ You are tired! Rest for another **{mins} minutes** before working again.", ephemeral=True)

        wages = random.randint(50, 300)
        user_data["cash"] += wages
        user_data["last_work"] = now

        data = self.load_data()
        data[str(interaction.user.id)] = user_data
        self.save_data(data)

        await interaction.response.send_message(f"💼 You worked a shift and earned **${wages:,}** in cash!", ephemeral=True)

    @econ.command(name="crime", description="Commit a risky heist for high cash payouts (3-hour cooldown)")
    async def econ_crime(self, interaction: discord.Interaction):
        user_data = self.get_user(interaction.user.id)
        now = datetime.now().timestamp()
        cooldown = 10800

        if now - user_data.get("last_crime", 0) < cooldown:
            remaining = int(cooldown - (now - user_data["last_crime"]))
            hours = remaining // 3600
            mins = (remaining % 3600) // 60
            return await interaction.response.send_message(f"⏱️ Lay low! You can attempt another crime in **{hours}h {mins}m**.", ephemeral=True)

        user_data["last_crime"] = now
        success_chance = 0.50

        if any("Fake ID" in item for item in user_data["inventory"]):
            success_chance += 0.15

        if random.random() < success_chance:
            payout = random.randint(500, 2500)
            user_data["cash"] += payout
            msg = f"🦹 **Successful Heist!** You pulled off the job and made **${payout:,}** cash!"
        else:
            fine = random.randint(200, 1000)
            user_data["cash"] = max(0, user_data["cash"] - fine)
            msg = f"🚨 **Busted!** The cops caught you and fined you **${fine:,}**!"

        data = self.load_data()
        data[str(interaction.user.id)] = user_data
        self.save_data(data)
        await interaction.response.send_message(msg, ephemeral=True)

    @econ.command(name="coinflip", description="Gamble your cash on a coin flip")
    @app_commands.describe(amount="Amount of cash to wager", choice="Choose heads or tails")
    @app_commands.choices(choice=[
        app_commands.Choice(name="Heads", value="heads"),
        app_commands.Choice(name="Tails", value="tails")
    ])
    async def econ_coinflip(self, interaction: discord.Interaction, amount: int, choice: str):
        if amount <= 0:
            return await interaction.response.send_message("❌ Wager must be greater than zero.", ephemeral=True)

        user_data = self.get_user(interaction.user.id)
        if user_data["cash"] < amount:
            return await interaction.response.send_message(f"❌ You only have **${user_data['cash']:,}** in your wallet!", ephemeral=True)

        win_chance = 0.55 if any("Lucky Coin" in item for item in user_data["inventory"]) else 0.50
        actual_flip = random.choice(["heads", "tails"])

        if choice.lower() == actual_flip:
            user_data["cash"] += amount
            outcome = f"🎉 **You Won!** The coin landed on **{actual_flip.upper()}**. You gained **${amount:,}**!"
        else:
            user_data["cash"] -= amount
            outcome = f"😢 **You Lost!** The coin landed on **{actual_flip.upper()}**. You lost **${amount:,}**."

        data = self.load_data()
        data[str(interaction.user.id)] = user_data
        self.save_data(data)
        await interaction.response.send_message(outcome, ephemeral=True)

    @econ.command(name="rich", description="View the server's top 10 wealthiest tycoons")
    async def econ_rich(self, interaction: discord.Interaction):
        data = self.load_data()
        if not data:
            return await interaction.response.send_message("❌ No economy data found yet.", ephemeral=True)

        wealth_list = []
        for uid, udata in data.items():
            total = udata.get("cash", 0) + udata.get("bank", 0)
            wealth_list.append((int(uid), total))

        wealth_list.sort(key=lambda x: x[1], reverse=True)
        top_10 = wealth_list[:10]

        embed = discord.Embed(title="🏆 Server Wealth Leaderboard", color=discord.Color.gold())
        description = ""
        for rank, (uid, total) in enumerate(top_10, 1):
            member = interaction.guild.get_member(uid)
            name = member.display_name if member else f"User ID: {uid}"
            description += f"**#{rank}** — {name} • **${total:,}** total net worth\n"

        embed.description = description
        await interaction.response.send_message(embed=embed)

    @econ.command(name="pay", description="Send cash from your wallet to another member")
    @app_commands.describe(member="Who to pay", amount="How much cash to send")
    async def pay(self, interaction: discord.Interaction, member: discord.Member, amount: app_commands.Range[int, 1]):
        if member.bot or member.id == interaction.user.id:
            return await interaction.response.send_message("❌ You can't pay yourself or a bot.", ephemeral=True)
        sender = self.get_user(interaction.user.id)
        if sender["cash"] < amount:
            return await interaction.response.send_message(
                f"❌ You only have **${sender['cash']:,}** cash. Withdraw from the bank first.", ephemeral=True)
        receiver = self.get_user(member.id)
        data = self.load_data()
        sender["cash"] -= amount
        receiver["cash"] += amount
        data[str(interaction.user.id)] = sender
        data[str(member.id)] = receiver
        self.save_data(data)
        await interaction.response.send_message(f"💸 {interaction.user.mention} paid {member.mention} **${amount:,}**.")

    @econ.command(name="trade", description="Trade cash or inventory items with another member")
    @app_commands.describe(
        member="Member to trade with",
        offer_cash="Cash you are offering",
        offer_item="Exact name of item you are offering",
        request_cash="Cash you are requesting",
        request_item="Exact name of item you are requesting"
    )
    async def econ_trade(
        self, 
        interaction: discord.Interaction, 
        member: discord.Member, 
        offer_cash: int = 0, 
        offer_item: str = None, 
        request_cash: int = 0, 
        request_item: str = None
    ):
        if member.id == interaction.user.id:
            return await interaction.response.send_message("❌ You cannot trade with yourself!", ephemeral=True)
        if member.bot:
            return await interaction.response.send_message("❌ You cannot trade with bots!", ephemeral=True)

        sender_data = self.get_user(interaction.user.id)
        receiver_data = self.get_user(member.id)

        if offer_cash < 0 or request_cash < 0:
            return await interaction.response.send_message("❌ Cash amounts cannot be negative.", ephemeral=True)

        if sender_data["cash"] < offer_cash:
            return await interaction.response.send_message(f"❌ You don't have **${offer_cash:,}** cash to offer!", ephemeral=True)
        if receiver_data["cash"] < request_cash:
            return await interaction.response.send_message(f"❌ {member.mention} doesn't have **${request_cash:,}** cash to fulfill your request!", ephemeral=True)

        if offer_item and offer_item not in sender_data["inventory"]:
            return await interaction.response.send_message(f"❌ You do not own `{offer_item}` in your inventory!", ephemeral=True)
        if request_item and request_item not in receiver_data["inventory"]:
            return await interaction.response.send_message(f"❌ {member.mention} does not own `{request_item}` in their inventory!", ephemeral=True)

        embed = discord.Embed(
            title="🤝 Trade Offer Request",
            description=f"{interaction.user.mention} has proposed a trade to {member.mention}!",
            color=discord.Color.blurple()
        )
        embed.add_field(
            name=f"📦 {interaction.user.display_name}'s Offer",
            value=f"• Cash: **${offer_cash:,}**\n• Item: **{offer_item or 'None'}**",
            inline=True
        )
        embed.add_field(
            name=f"📥 Requesting from {member.display_name}",
            value=f"• Cash: **${request_cash:,}**\n• Item: **{request_item or 'None'}**",
            inline=True
        )

        view = TradeView(self, interaction.user, member, offer_cash, offer_item, request_cash, request_item)
        await interaction.response.send_message(content=f"{member.mention}, you have a new trade request!", embed=embed, view=view)

    @admin.command(name="add-money", description="[Developer Only] Add cash balance to a user")
    @app_commands.describe(member="Member to add cash to", amount="Amount of cash to add")
    async def admin_add_money(self, interaction: discord.Interaction, member: discord.Member, amount: int):
        if interaction.user.id != OWNER_ID:
            return await interaction.response.send_message("❌ You do not have permission to use this command.", ephemeral=True)
        if amount <= 0:
            return await interaction.response.send_message("❌ Please specify an amount greater than 0.", ephemeral=True)
        
        user_data = self.get_user(member.id)
        user_data["cash"] += amount
        data = self.load_data()
        data[str(member.id)] = user_data
        self.save_data(data)
        
        await interaction.response.send_message(f"💸 Added **${amount:,}** to {member.mention}'s balance. New Balance: **${user_data['cash']:,}**", ephemeral=True)

    @admin.command(name="remove-money", description="[Developer Only] Remove cash balance from a user")
    @app_commands.describe(member="Member to remove cash from", amount="Amount of cash to remove")
    async def admin_remove_money(self, interaction: discord.Interaction, member: discord.Member, amount: int):
        if interaction.user.id != OWNER_ID:
            return await interaction.response.send_message("❌ You do not have permission to use this command.", ephemeral=True)
        if amount <= 0:
            return await interaction.response.send_message("❌ Please specify an amount greater than 0.", ephemeral=True)
        
        user_data = self.get_user(member.id)
        user_data["cash"] = max(0, user_data["cash"] - amount)
        data = self.load_data()
        data[str(member.id)] = user_data
        self.save_data(data)
        
        await interaction.response.send_message(f"💸 Removed **${amount:,}** from {member.mention}'s balance. New Balance: **${user_data['cash']:,}**", ephemeral=True)

    @shop.command(name="view", description="Browse available items in the server shop with interactive pagination")
    async def shop_view(self, interaction: discord.Interaction):
        view = ShopPaginationView(interaction.user)
        await interaction.response.send_message(embed=view.create_embed(), view=view, ephemeral=True)

    @shop.command(name="inventory", description="View all items currently stored in your inventory")
    async def shop_inventory(self, interaction: discord.Interaction):
        user_data = self.get_user(interaction.user.id)
        inventory = user_data["inventory"]

        if not inventory:
            return await interaction.response.send_message("🎒 Your inventory is completely empty! Check out `/shop view` to buy items.", ephemeral=True)

        embed = discord.Embed(title=f"🎒 {interaction.user.display_name}'s Inventory", color=discord.Color.blurple())
        item_counts = {item: inventory.count(item) for item in set(inventory)}
        desc = ""
        for item, count in item_counts.items():
            count_str = f"(x{count})" if count > 1 else ""
            desc += f"• **{item_label(item)}** {count_str}\n"

        embed.description = desc
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @shop.command(name="sell", description="Sell an item back from your inventory for 50% of its shop value")
    @app_commands.describe(item_name="Exact name of the item from your inventory")
    async def shop_sell(self, interaction: discord.Interaction, item_name: str):
        user_data = self.get_user(interaction.user.id)
        inventory = user_data["inventory"]

        q = item_name.lower().strip()
        matched_item = next((item for item in inventory if q == item.lower() or q == item_label(item).lower()), None) \
            or next((item for item in inventory if q in item.lower() or q in item_label(item).lower()), None)
        if not matched_item:
            return await interaction.response.send_message(f"❌ You don't own any item matching '**{item_name}**'!", ephemeral=True)

        item_price = 0
        for info in SHOP_ITEMS.values():
            if info["name"].lower() == matched_item.lower():
                item_price = info["price"]
                break

        if matched_item in LOOT_ITEMS:
            refund = LOOT_ITEMS[matched_item]["price"]
        else:
            refund = int(item_price * 0.50) if item_price > 0 else 100
        inventory.remove(matched_item)
        user_data["cash"] += refund

        data = self.load_data()
        data[str(interaction.user.id)] = user_data
        self.save_data(data)

        await interaction.response.send_message(f"💵 Sold **{item_label(matched_item)}** for **${refund:,}**!", ephemeral=True)

    @shop.command(name="buy", description="Purchase an item from the shop by its ID number")
    @app_commands.describe(item_id="The ID number of the item you want to buy (1 to 20)")
    async def shop_buy(self, interaction: discord.Interaction, item_id: int):
        if item_id not in SHOP_ITEMS:
            return await interaction.response.send_message("❌ Invalid item ID! Check `/shop view`.", ephemeral=True)

        item = SHOP_ITEMS[item_id]
        item_name = item["name"]
        price = item["price"]
        
        user_data = self.get_user(interaction.user.id)
        if user_data["cash"] < price:
            return await interaction.response.send_message(f"❌ You need **${price:,}** in cash, but you only have **${user_data['cash']:,}**!", ephemeral=True)

        user_data["cash"] -= price
        if isinstance(user_data["inventory"], str):
            user_data["inventory"] = [user_data["inventory"]] if user_data["inventory"] else []
        
        data = self.load_data()
        uid = str(interaction.user.id)

        if item_id == 1:
            role = interaction.guild.get_role(VIP_ROLE_ID)
            user_data["inventory"].append(item_name)
            data[uid] = user_data
            self.save_data(data)
            if role:
                try:
                    await interaction.user.add_roles(role, reason="Purchased V.I.P Role Pass")
                    return await interaction.response.send_message(f"🎉 Purchased **{item_name}**! The VIP role has been added to your profile.", ephemeral=True)
                except discord.Forbidden:
                    return await interaction.response.send_message(f"✅ Purchased **{item_name}**, but I lack permissions to assign the VIP role!", ephemeral=True)
            return await interaction.response.send_message(f"✅ Purchased **{item_name}**, but the VIP role ID isn't configured properly.", ephemeral=True)

        elif item_id == 3:
            user_data["double_xp_charges"] = user_data.get("double_xp_charges", 0) + 50
            user_data["inventory"].append(item_name)
            data[uid] = user_data
            self.save_data(data)
            return await interaction.response.send_message(f"⚡ Bought **{item_name}**! Your next **50 messages** will grant double XP.", ephemeral=True)

        elif item_id == 6:
            payout = random.randint(100, 10000)
            user_data["cash"] += payout
            data[uid] = user_data
            self.save_data(data)
            return await interaction.response.send_message(f"📦 **Mystery Box Opened!** Found **${payout:,}** inside and added it to your wallet.", ephemeral=True)

        user_data["inventory"].append(item_name)
        data[uid] = user_data
        self.save_data(data)
        await interaction.response.send_message(f"✅ Successfully bought **{item_name}** for **${price:,}**!", ephemeral=True)

    @shop.command(name="use", description="Use or activate a special utility item from your inventory")
    @app_commands.describe(item_name="Exact name or keyword of the item")
    async def shop_use(self, interaction: discord.Interaction, item_name: str):
        user_data = self.get_user(interaction.user.id)
        inventory = user_data["inventory"]

        matched_item = next((item for item in inventory if item_name.lower() in item.lower()), None)
        if not matched_item:
            return await interaction.response.send_message(f"❌ You don't own any item matching '**{item_name}**'!", ephemeral=True)

        if "Custom Color" in matched_item:
            try:
                role = await interaction.guild.create_role(name=f"Color-{interaction.user.name}", color=discord.Color.random())
                await interaction.user.add_roles(role)
                return await interaction.response.send_message("🎨 **Custom Color Unlocked!** Created and assigned a unique color role.", ephemeral=True)
            except discord.Forbidden:
                return await interaction.response.send_message("❌ I lack permissions to create and assign color roles!", ephemeral=True)

        elif "Name Change Token" in matched_item:
            inventory.remove(matched_item)
            self.save_data(self.load_data())
            return await interaction.response.send_message("🏷️ **Token Activated!** You can bypass nickname cooldowns now. (Token consumed)", ephemeral=True)

        elif "Coffee Mug" in matched_item:
            inventory.remove(matched_item)
            self.save_data(self.load_data())
            return await interaction.response.send_message("☕ **Energized!** Work/Crime cooldowns refreshed/shortened. (Mug consumed)", ephemeral=True)

        elif "Golden Key" in matched_item:
            return await interaction.response.send_message("🗝️ **The Golden Key glows!** Secret Vault Code: `LUKE-777-SECURE`. Use `/secret-vault`.", ephemeral=True)

        await interaction.response.send_message(f"✨ You inspected your **{matched_item}**!", ephemeral=True)

    @app_commands.command(name="secret-vault", description="[Secret] Access the hidden chamber using your Golden Key")
    async def secret_vault(self, interaction: discord.Interaction):
        user_data = self.get_user(interaction.user.id)
        if not any("Golden Key" in item for item in user_data["inventory"]):
            return await interaction.response.send_message("❌ Access Denied! You need a **Golden Key** (#9) in your inventory.", ephemeral=True)

        secret_payout = random.randint(5000, 20000)
        user_data["cash"] += secret_payout
        data = self.load_data()
        data[str(interaction.user.id)] = user_data
        self.save_data(data)

        await interaction.response.send_message(f"🎉 **Vault Unlocked!** You hacked the mainframe and looted **${secret_payout:,}** in crypto assets!", ephemeral=True)

async def setup(bot):
    await bot.add_cog(EconomySystem(bot))