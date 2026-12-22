import discord
from discord.ext import commands
from discord import app_commands
import json
import os
import math
import random

ECON_FILE = "moderation_data.json"

class CryptoPaginationView(discord.ui.View):
    def __init__(self, market_data):
        super().__init__(timeout=60.0)
        self.market_data = list(market_data.items())
        self.page = 0
        self.per_page = 10
        self.max_pages = math.ceil(len(self.market_data) / self.per_page)
        self.update_buttons()

    def update_buttons(self):
        self.prev_button.disabled = self.page == 0
        self.next_button.disabled = self.page >= self.max_pages - 1

    def build_embed(self):
        embed = discord.Embed(
            title="📈 LUKE.exe Advanced Global Crypto Exchange",
            description=f"Page **{self.page + 1}** of **{self.max_pages}** — Live market prices fluctuate dynamically.",
            color=discord.Color.from_rgb(0, 255, 128)
        )
        
        start = self.page * self.per_page
        end = start + self.per_page
        chunk = self.market_data[start:end]

        for coin, price in chunk:
            formatted_price = f"${price:,.4f}" if price < 1 else f"${price:,.2f}"
            embed.add_field(name=f"🪙 ${coin}", value=f"Price: **{formatted_price}**", inline=True)
            
        embed.set_footer(text="Use /crypto buy, /crypto sell, /crypto stake, and /crypto news to trade.")
        return embed

    @discord.ui.button(label="◀️ Previous", style=discord.ButtonStyle.secondary, custom_id="prev_page")
    async def prev_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.page > 0:
            self.page -= 1
            self.update_buttons()
            await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="Next ▶️", style=discord.ButtonStyle.secondary, custom_id="next_page")
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.page < self.max_pages - 1:
            self.page += 1
            self.update_buttons()
            await interaction.response.edit_message(embed=self.build_embed(), view=self)

class CryptoMarket(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.market_prices = {
            "BTC": 85453.00, "ETH": 2729.64, "SOL": 116.41, "BNB": 788.79,
            "XRP": 1.51, "ADA": 0.72, "AVAX": 24.50, "LINK": 14.85,
            "DOT": 4.20, "NEAR": 3.95, "TON": 5.80, "RENDER": 6.15,
            "SUI": 2.45, "MATIC": 0.35, "UNI": 8.90, "ATOM": 4.10,
            "LTC": 85.20, "XLM": 0.22, "DOGE": 0.099, "SHIB": 0.000018,
            "PEPE": 0.000009, "LUKE": 1412.53, "CYBER": 44.39, "VOID": 0.045
        }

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

    def fluctuate_market(self):
        for coin in self.market_prices:
            change_percent = random.uniform(-0.04, 0.04)
            new_price = self.market_prices[coin] * (1 + change_percent)
            self.market_prices[coin] = round(max(0.000001, new_price), 6)

    # Parent group command: /crypto
    crypto_group = app_commands.Group(name="crypto", description="📈 Advanced global crypto exchange and wallet management")

    @crypto_group.command(name="market", description="📈 View multi-page advanced crypto exchange prices and trends")
    async def crypto_market(self, interaction: discord.Interaction):
        self.fluctuate_market()
        view = CryptoPaginationView(self.market_prices)
        await interaction.response.send_message(embed=view.build_embed(), view=view)

    @crypto_group.command(name="portfolio", description="💼 View your crypto holdings, staking yields, and net worth")
    async def crypto_portfolio(self, interaction: discord.Interaction):
        data = self.load_data()
        uid = str(interaction.user.id)

        if uid not in data or ("crypto" not in data[uid] and "staking" not in data[uid]):
            return await interaction.response.send_message("Your portfolio is empty! Buy assets with `/crypto buy`.", ephemeral=True)

        user_crypto = data[uid].get("crypto", {})
        user_staking = data[uid].get("staking", {})
        
        embed = discord.Embed(
            title=f"{interaction.user.display_name}'s Elite Crypto Portfolio",
            description="Breakdown of wallet holdings and locked staking pools:",
            color=discord.Color.gold()
        )

        total_value = 0
        
        if user_crypto:
            crypto_text = ""
            for coin, amt in user_crypto.items():
                if amt > 0:
                    val = amt * self.market_prices.get(coin, 0)
                    total_value += val
                    crypto_text += f"**{amt:,.4f} ${coin}** (~${val:,.2f})\n"
            if crypto_text:
                embed.add_field(name="🪙 Liquid Wallet Holdings", value=crypto_text, inline=False)

        if user_staking:
            stake_text = ""
            for coin, amt in user_staking.items():
                if amt > 0:
                    val = amt * self.market_prices.get(coin, 0)
                    total_value += val
                    stake_text += f"**{amt:,.4f} ${coin}** (Staking Yield Active)\n"
            if stake_text:
                embed.add_field(name="🔒 Staked Pools (Passive Yield)", value=stake_text, inline=False)

        embed.add_field(name="💰 Total Combined Net Worth", value=f"**${total_value:,.2f}**", inline=False)
        embed.set_thumbnail(url=interaction.user.display_avatar.url)
        await interaction.response.send_message(embed=embed)

    @crypto_group.command(name="buy", description="🪙 Purchase cryptocurrency using cash and bank balance")
    @app_commands.describe(token="Token ticker symbol (e.g. BTC, ETH, LUKE)", amount="How many coins to buy")
    async def crypto_buy(self, interaction: discord.Interaction, token: str, amount: float):
        token = token.upper()
        if token not in self.market_prices:
            return await interaction.response.send_message(f"Unknown token symbol `{token}`!", ephemeral=True)
        if amount <= 0:
            return await interaction.response.send_message("Amount must be greater than 0.", ephemeral=True)

        cost = round(self.market_prices[token] * amount, 2)
        data = self.load_data()
        uid = str(interaction.user.id)

        if uid not in data:
            data[uid] = {"cash": 500, "bank": 0, "inventory": ""}
            self.save_data(data)

        user_cash = data[uid].get("cash", 0)
        user_bank = data[uid].get("bank", 0)
        total_wealth = user_cash + user_bank

        if total_wealth < cost:
            return await interaction.response.send_message(f"Insufficient funds! You need **${cost:,.2f}**, but you have **${total_wealth:,.2f}** total.", ephemeral=True)

        if user_cash >= cost:
            data[uid]["cash"] -= cost
        else:
            remainder = cost - user_cash
            data[uid]["cash"] = 0
            data[uid]["bank"] -= remainder

        if "crypto" not in data[uid]:
            data[uid]["crypto"] = {}
        data[uid]["crypto"][token] = data[uid]["crypto"].get(token, 0.0) + amount
        self.save_data(data)

        embed = discord.Embed(title="Purchase Successful", description=f"Bought **{amount:,.4f} ${token}** for **${cost:,.2f}**.", color=discord.Color.green())
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @crypto_group.command(name="sell", description="💸 Liquidate crypto back into wallet cash")
    @app_commands.describe(token="Token ticker symbol", amount="How many coins to sell")
    async def crypto_sell(self, interaction: discord.Interaction, token: str, amount: float):
        token = token.upper()
        if token not in self.market_prices:
            return await interaction.response.send_message("Unknown token symbol!", ephemeral=True)
        if amount <= 0:
            return await interaction.response.send_message("Amount must be greater than 0.", ephemeral=True)

        data = self.load_data()
        uid = str(interaction.user.id)

        if uid not in data or "crypto" not in data[uid] or data[uid]["crypto"].get(token, 0) < amount:
            owned = data.get(uid, {}).get("crypto", {}).get(token, 0)
            return await interaction.response.send_message(f"You only hold `{owned:,.4f} ${token}` in your wallet!", ephemeral=True)

        payout = round(self.market_prices[token] * amount, 2)
        data[uid]["crypto"][token] -= amount
        if data[uid]["crypto"][token] <= 0:
            del data[uid]["crypto"][token]

        data[uid]["cash"] = data[uid].get("cash", 0) + payout
        self.save_data(data)

        embed = discord.Embed(title="Liquidation Successful", description=f"Sold **{amount:,.4f} ${token}** for **${payout:,.2f}** cash.", color=discord.Color.blue())
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @crypto_group.command(name="stake", description="🔒 Stake your crypto tokens into a high-yield pool")
    @app_commands.describe(token="Token symbol to stake", amount="Amount to lock into staking")
    async def crypto_stake(self, interaction: discord.Interaction, token: str, amount: float):
        token = token.upper()
        if token not in self.market_prices:
            return await interaction.response.send_message("Unknown token symbol!", ephemeral=True)
        if amount <= 0:
            return await interaction.response.send_message("Amount must be greater than 0.", ephemeral=True)

        data = self.load_data()
        uid = str(interaction.user.id)

        if uid not in data or "crypto" not in data[uid] or data[uid]["crypto"].get(token, 0) < amount:
            return await interaction.response.send_message(f"You don't have enough liquid **${token}** in your wallet to stake!", ephemeral=True)

        data[uid]["crypto"][token] -= amount
        if "staking" not in data[uid]:
            data[uid]["staking"] = {}
        data[uid]["staking"][token] = data[uid]["staking"].get(token, 0.0) + amount
        self.save_data(data)

        embed = discord.Embed(title="Staking Pool Locked", description=f"Successfully locked **{amount:,.4f} ${token}** into the staking vault.", color=discord.Color.purple())
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @crypto_group.command(name="news", description="📰 Read breaking darknet crypto insider news and market rumors")
    async def crypto_news(self, interaction: discord.Interaction):
        headlines = [
            "🚨 **RUMOR:** Whale wallet moves 5,000 BTC into an unknown cold storage vault. Volatility incoming!",
            "💥 **BREAKING:** Core developers announce a massive protocol upgrade. Token surges!",
            "📉 **ALERT:** Sudden regulatory scrutiny on low-cap meme tokens triggers panic selling.",
            "🚀 **ALPHA:** Insiders hint that `$CYBER` is about to partner with a major darknet syndicate.",
            "⚡ **FLASH:** Layer-2 gas fees spike by 400% amid heavy network congestion."
        ]
        chosen = random.choice(headlines)
        embed = discord.Embed(title="📰 Market Terminal — Live Feed", description=chosen, color=discord.Color.dark_orange())
        await interaction.response.send_message(embed=embed)

    @crypto_group.command(name="rank", description="🏆 View the top crypto millionaire whales in the server")
    async def crypto_rank(self, interaction: discord.Interaction):
        data = self.load_data()
        leaderboard = []

        for uid, info in data.items():
            net_worth = 0
            if "crypto" in info:
                net_worth += sum(amt * self.market_prices.get(coin, 0) for coin, amt in info["crypto"].items())
            if "staking" in info:
                net_worth += sum(amt * self.market_prices.get(coin, 0) for coin, amt in info["staking"].items())

            if net_worth > 0:
                try:
                    member = interaction.guild.get_member(int(uid)) or await self.bot.fetch_member(int(uid))
                    name = member.display_name
                except:
                    name = f"User ID: {uid}"
                leaderboard.append((name, net_worth))

        if not leaderboard:
            return await interaction.response.send_message("No active investors found in the server!", ephemeral=True)

        leaderboard.sort(key=lambda x: x[1], reverse=True)
        embed = discord.Embed(title="🏆 Server Crypto Whale Leaderboard", description="Ranking wealthiest investors:", color=discord.Color.purple())

        for idx, (name, net_worth) in enumerate(leaderboard[:10], start=1):
            medal = "🥇" if idx == 1 else "🥈" if idx == 2 else "🥉" if idx == 3 else f"`#{idx}`"
            embed.add_field(name=f"{medal} {name}", value=f"Total Net Worth: **${net_worth:,.2f}**", inline=False)

        await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(CryptoMarket(bot))