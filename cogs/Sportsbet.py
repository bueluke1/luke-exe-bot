import discord
from discord.ext import commands, tasks
from discord import app_commands
import aiohttp
import os
from datetime import datetime, timezone

class SportsPaginatorView(discord.ui.View):
    def __init__(self, embeds):
        super().__init__(timeout=180)
        self.embeds = embeds
        self.current_page = 0
        self.update_buttons()

    def update_buttons(self):
        self.prev_button.disabled = self.current_page == 0
        self.next_button.disabled = self.current_page == len(self.embeds) - 1

    @discord.ui.button(label="◀ Previous", style=discord.ButtonStyle.secondary, disabled=True)
    async def prev_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.current_page > 0:
            self.current_page -= 1
            self.update_buttons()
            await interaction.response.edit_message(embed=self.embeds[self.current_page], view=self)

    @discord.ui.button(label="Next ▶", style=discord.ButtonStyle.primary)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.current_page < len(self.embeds) - 1:
            self.current_page += 1
            self.update_buttons()
            await interaction.response.edit_message(embed=self.embeds[self.current_page], view=self)

class SportsBet(commands.Cog):
    bet_group = app_commands.Group(name="bet", description="🏈 Sports odds, picks, parlays and virtual bets", guild_only=True)

    def __init__(self, bot):
        self.bot = bot
        self.alert_channel_id = None # Configured via /bet alerts
        
        # New Feature State Dictionaries
        self.user_balances = {}       # {user_id: float} -> Simulated Bankroll (starts at $1,000)
        self.user_bets = {}           # {user_id: list of active virtual bets}
        self.tracked_teams = {}       # {user_id: [team_name1, team_name2]}

        self.background_alert_loop.start()

    def cog_unload(self):
        self.background_alert_loop.cancel()

    def get_user_balance(self, user_id: int) -> float:
        if user_id not in self.user_balances:
            self.user_balances[user_id] = 1000.0  # Default starting simulation bankroll
        return self.user_balances[user_id]

    def odds_to_probability(self, odds: int) -> float:
        if odds > 0:
            return round(100 / (odds + 100) * 100, 1)
        else:
            return round((-odds / (-odds + 100)) * 100, 1)

    def american_to_decimal(self, odds: int) -> float:
        if odds > 0:
            return (odds / 100.0) + 1.0
        else:
            return (100.0 / abs(odds)) + 1.0

    def decimal_to_american(self, decimal: float) -> int:
        if decimal >= 2.0:
            return int(round((decimal - 1.0) * 100))
        else:
            return int(round(-100.0 / (decimal - 1.0)))

    def make_progress_bar(self, percentage: float, length: int = 10) -> str:
        filled = int(round(length * (percentage / 100)))
        return "█" * filled + "░" * (length - filled)

    def datetime_to_unix(self, commence_str: str) -> int:
        try:
            dt = datetime.fromisoformat(commence_str.replace("Z", "+00:00"))
            return int(dt.timestamp())
        except Exception:
            return int(datetime.now(timezone.utc).timestamp())

    @tasks.loop(hours=2)
    async def background_alert_loop(self):
        """Background task that automatically pushes high-edge arbs/value and scans tracked team feeds."""
        if not self.alert_channel_id:
            return
        
        channel = self.bot.get_channel(self.alert_channel_id)
        if not channel:
            return

        api_key = os.getenv("ODDS_API_KEY")
        if not api_key:
            return

        url = f"https://api.the-odds-api.com/v4/sports/americanfootball_nfl/odds/?apiKey={api_key}&regions=us&markets=h2h&oddsFormat=american"
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status != 200:
                    return
                data = await response.json()

        if not data:
            return

        # 1. Standard High-Edge Arbitrage Alerts
        for match in data[:2]:
            home_team = match.get("home_team")
            away_team = match.get("away_team")
            bookmakers = match.get("bookmakers", [])
            if len(bookmakers) < 2:
                continue

            best_home_price, best_home_book = -999999, ""
            best_away_price, best_away_book = -999999, ""

            for bm in bookmakers:
                bm_title = bm.get("title")
                for market in bm.get("markets", []):
                    if market.get("key") == "h2h":
                        for outcome in market.get("outcomes", []):
                            name, price = outcome.get("name"), outcome.get("price")
                            if name == home_team and price > best_home_price:
                                best_home_price, best_home_book = price, bm_title
                            elif name == away_team and price > best_away_price:
                                best_away_price, best_away_book = price, bm_title

            if best_home_price != -999999 and best_away_price != -999999:
                dec_home = self.american_to_decimal(best_home_price)
                dec_away = self.american_to_decimal(best_away_price)
                implied_prob = (1 / dec_home) + (1 / dec_away)
                
                if implied_prob < 1.0:
                    profit_margin = round((1 - implied_prob) * 100, 2)
                    embed = discord.Embed(
                        title="🚨 **LUKE.exe Automated Arbitrage Alert**",
                        description=f"Matchup: **{home_team} vs {away_team}**\nEstimated Margin: **+{profit_margin}%**",
                        color=discord.Color.red()
                    )
                    embed.add_field(name=home_team, value=f"`{best_home_price}` via **{best_home_book}**", inline=True)
                    embed.add_field(name=away_team, value=f"`{best_away_price}` via **{best_away_book}**", inline=True)
                    embed.set_footer(text="LUKE.exe Automated Background Feed")
                    await channel.send(embed=embed)
                    break

        # 2. Tracked Team Targeted Alerts Check
        if self.tracked_teams:
            for match in data:
                home = match.get("home_team", "")
                away = match.get("away_team", "")
                
                for user_id, team_list in self.tracked_teams.items():
                    for t_name in team_list:
                        if t_name.lower() in home.lower() or t_name.lower() in away.lower():
                            user_obj = self.bot.get_user(user_id)
                            mention_str = user_obj.mention if user_obj else f"<@!{user_id}>"
                            
                            bm_list = match.get("bookmakers", [])
                            line_info = "Line data publishing soon."
                            if bm_list:
                                mkts = bm_list[0].get("markets", [])
                                for m in mkts:
                                    if m.get("key") == "h2h":
                                        outs = m.get("outcomes", [])
                                        line_info = " | ".join([f"**{o.get('name')}**: `{o.get('price')}`" for o in outs])

                            embed = discord.Embed(
                                title="🚨 **LUKE.exe Tracked Team Alert**",
                                description=f"Target squad **{t_name}** detected in upcoming schedule feed!\nMatchup: **{home} vs {away}**\n\nLatest Odds: {line_info}",
                                color=discord.Color.magenta()
                            )
                            embed.set_footer(text="LUKE.exe Custom Team Radar")
                            await channel.send(content=mention_str, embed=embed)
                            break

    @background_alert_loop.before_loop
    async def before_background_alert_loop(self):
        await self.bot.wait_until_ready()

    @bet_group.command(name="alerts", description="🔔 Configure the active channel for automated background betting alerts")
    @app_commands.checks.has_permissions(administrator=True)
    async def setupalerts(self, interaction: discord.Interaction):
        self.alert_channel_id = interaction.channel.id
        await interaction.response.send_message(f"✅ **[LUKE.exe System]** This channel has been linked for automated live arbitrage, value, and tracked team alerts!", ephemeral=False)

    @bet_group.command(name="track", description="🎯 Register a team name to receive custom background pings when they play")
    @app_commands.describe(team_name="Name of the team to track (e.g., Ravens, Chiefs, Commanders)")
    async def trackteam(self, interaction: discord.Interaction, team_name: str):
        uid = interaction.user.id
        if uid not in self.tracked_teams:
            self.tracked_teams[uid] = []
        
        if team_name.lower() in [t.lower() for t in self.tracked_teams[uid]]:
            await interaction.response.send_message(f"⚠️ **[LUKE.exe Radar]** You are already tracking **{team_name}**!", ephemeral=True)
            return

        self.tracked_teams[uid].append(team_name)
        await interaction.response.send_message(f"✅ **[LUKE.exe Radar]** Successfully added **{team_name}** to your tracking roster! You will receive pings when active lines drop.", ephemeral=False)

    @bet_group.command(name="bankroll", description="💵 Check your virtual simulated betting balance, active portfolio, and overall metrics")
    async def bankroll(self, interaction: discord.Interaction):
        uid = interaction.user.id
        bal = self.get_user_balance(uid)
        active_wagers = self.user_bets.get(uid, [])

        embed = discord.Embed(
            title=f"💼 **LUKE.exe Virtual Portfolio • {interaction.user.display_name}**",
            description=f"Available Simulation Balance: **${bal:,.2f}**\nActive Pending Wagers: `{len(active_wagers)} ticket(s)`",
            color=discord.Color.green()
        )

        if active_wagers:
            ticket_lines = []
            for idx, w in enumerate(active_wagers[:5], 1):
                ticket_lines.append(f"**#{idx}** | Stake: `${w['stake']:,.2f}` on **{w['selection']}** (`{w['odds']}`)")
            embed.add_field(name="📋 Active Slips", value="\n".join(ticket_lines), inline=False)
        else:
            embed.add_field(name="📋 Active Slips", value="No pending virtual wagers. Use `/bet place` to lock in action!", inline=False)

        embed.set_footer(text="LUKE.exe Terminal • Virtual Bankroll Manager")
        await interaction.response.send_message(embed=embed, ephemeral=False)

    @bet_group.command(name="place", description="🎲 Place a virtual simulation wager on a team's live moneyline odds")
    @app_commands.describe(team="Team to back", stake="Wager amount from your virtual bankroll", sport_key="Sport category code")
    async def placebet(self, interaction: discord.Interaction, team: str, stake: float, sport_key: str = "americanfootball_nfl"):
        uid = interaction.user.id
        bal = self.get_user_balance(uid)

        if stake <= 0:
            await interaction.response.send_message("❌ **[LUKE.exe Error]** Stake must be greater than zero.", ephemeral=True)
            return
        if stake > bal:
            await interaction.response.send_message(f"❌ **[LUKE.exe Bankroll]** Insufficient funds! Your current balance is **${bal:,.2f}**.", ephemeral=True)
            return

        api_key = os.getenv("ODDS_API_KEY")
        if not api_key:
            await interaction.response.send_message("❌ **[LUKE.exe Error]** `ODDS_API_KEY` missing.", ephemeral=True)
            return

        url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds/?apiKey={api_key}&regions=us&markets=h2h&oddsFormat=american"
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status != 200:
                    await interaction.response.send_message("⚠️ **[LUKE.exe Warning]** Could not connect to odds service.", ephemeral=True)
                    return
                data = await response.json()

        target_odd, book_name = None, None
        for match in data:
            for bm in match.get("bookmakers", []):
                for mkt in bm.get("markets", []):
                    if mkt.get("key") == "h2h":
                        for out in mkt.get("outcomes", []):
                            if team.lower() in out.get("name", "").lower():
                                target_odd = out.get("price")
                                book_name = bm.get("title")
                                team_matched = out.get("name")
                                break
                if target_odd:
                    break
            if target_odd:
                break

        if not target_odd:
            await interaction.response.send_message(f"❌ **[LUKE.exe Notice]** Could not find active moneyline odds for team matching **{team}**.", ephemeral=True)
            return

        # Deduct stake from virtual bankroll
        self.user_balances[uid] -= stake
        if uid not in self.user_bets:
            self.user_bets[uid] = []

        dec_multiplier = self.american_to_decimal(target_odd)
        payout = stake * dec_multiplier

        self.user_bets[uid].append({
            "selection": team_matched,
            "stake": stake,
            "odds": target_odd,
            "payout": payout,
            "book": book_name
        })

        odd_fmt = f"+{target_odd}" if target_odd > 0 else str(target_odd)
        embed = discord.Embed(
            title="🎲 **LUKE.exe Virtual Bet Confirmed**",
            description=f"Wager successfully locked into the simulation ledger!",
            color=discord.Color.blue()
        )
        embed.add_field(name="Selection", value=f"**{team_matched}** (`{odd_fmt}`) via {book_name}", inline=False)
        embed.add_field(name="Financial Breakdown", value=f"Wagered: `${stake:,.2f}`\nPotential Payout: **${payout:,.2f}**\nRemaining Bankroll: **${self.user_balances[uid]:,.2f}**", inline=False)
        embed.set_footer(text="LUKE.exe Terminal • Simulation Ledger")
        await interaction.response.send_message(embed=embed, ephemeral=False)

    @bet_group.command(name="leaderboard", description="🏆 View the top simulated bankroll holders in the server")
    async def leaderboard(self, interaction: discord.Interaction):
        if not self.user_balances:
            await interaction.response.send_message("❌ **[LUKE.exe Notice]** No active simulation accounts found yet.", ephemeral=True)
            return

        sorted_users = sorted(self.user_balances.items(), key=lambda x: x[1], reverse=True)
        embed = discord.Embed(
            title="🏆 **LUKE.exe Simulation Bankroll Leaderboard**",
            description="Top simulated sharps ranked by total virtual net worth",
            color=discord.Color.gold()
        )

        lines = []
        for rank, (uid, bal) in enumerate(sorted_users[:10], 1):
            user_obj = self.bot.get_user(uid)
            name = user_obj.display_name if user_obj else f"User ID: {uid}"
            medal = "🥇" if rank == 1 else ("🥈" if rank == 2 else ("🥉" if rank == 3 else f"`#{rank}`"))
            lines.append(f"{medal} **{name}** — Balance: **${bal:,.2f}**")

        embed.add_field(name="Rankings", value="\n".join(lines), inline=False)
        embed.set_footer(text="LUKE.exe Terminal • Sharp Leaderboard")
        await interaction.response.send_message(embed=embed, ephemeral=False)

    @bet_group.command(name="grade", description="🤖 Run algorithmic confidence scoring & risk profiling on any team matchup")
    @app_commands.describe(team="Team name to analyze", sport_key="Sport code")
    async def gradebet(self, interaction: discord.Interaction, team: str, sport_key: str = "americanfootball_nfl"):
        await interaction.response.defer(ephemeral=False)
        api_key = os.getenv("ODDS_API_KEY")
        if not api_key:
            await interaction.followup.send("❌ **[LUKE.exe Error]** `ODDS_API_KEY` missing.", ephemeral=True)
            return

        url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds/?apiKey={api_key}&regions=us&markets=h2h,spreads&oddsFormat=american"
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status != 200:
                    await interaction.followup.send("⚠️ **[LUKE.exe Warning]** Could not fetch market pricing for grading.", ephemeral=True)
                    return
                data = await response.json()

        target_match = None
        for match in data:
            if team.lower() in match.get("home_team", "").lower() or team.lower() in match.get("away_team", "").lower():
                target_match = match
                break

        if not target_match:
            await interaction.followup.send(f"❌ **[LUKE.exe Notice]** Could not find active data matching team **{team}**.", ephemeral=True)
            return

        home = target_match.get("home_team")
        away = target_match.get("away_team")
        bms = target_match.get("bookmakers", [])
        if not bms:
            await interaction.followup.send("❌ **[LUKE.exe Notice]** Markets locked for grading.", ephemeral=True)
            return

        # Aggregate prices to check consensus variance
        prices = []
        for bm in bms:
            for mkt in bm.get("markets", []):
                if mkt.get("key") == "h2h":
                    for out in mkt.get("outcomes", []):
                        if team.lower() in out.get("name", "").lower():
                            prices.append(out.get("price"))

        if not prices:
            await interaction.followup.send("❌ **[LUKE.exe Notice]** Insufficient pricing depth to run confidence engine.", ephemeral=True)
            return

        avg_price = sum(prices) / len(prices)
        prob = self.odds_to_probability(int(avg_price))

        # Algorithmic Confidence Calculation (Scale 1 to 10)
        # Based on implied probability and price variance dispersion
        confidence_score = min(max(round((prob / 10) + (len(prices) * 0.3), 1), 1.0), 10.0)
        
        if confidence_score >= 7.5:
            risk_rating = "🟢 LOW RISK (Solid Consensus Lock)"
            embed_color = discord.Color.green()
        elif confidence_score >= 5.0:
            risk_rating = "🟡 MEDIUM RISK (Standard Market Play)"
            embed_color = discord.Color.gold()
        else:
            risk_rating = "🔴 DEGEN PLAY (High Volatility / Underdog Value)"
            embed_color = discord.Color.red()

        embed = discord.Embed(
            title=f"🤖 **LUKE.exe AI Confidence Grader • {team}**",
            description=f"Matchup: **{home} vs {away}**\nAggregated across `{len(prices)}` sportsbooks",
            color=embed_color
        )
        embed.add_field(name="📊 Algorithmic Metrics", value=f"Confidence Rating: **{confidence_score} / 10**\nRisk Assessment: **{risk_rating}**\nImplied Win Probability: **{prob}%** (Avg Price: `{int(avg_price)}`)", inline=False)
        embed.set_footer(text="LUKE.exe Terminal • Statistical Confidence Engine")
        await interaction.followup.send(embed=embed)

    @bet_group.command(name="scores", description="🔴 Track live real-time scores and game statuses for active matches")
    @app_commands.describe(sport_key="The sport code (e.g., americanfootball_nfl, basketball_nba)")
    async def livescores(self, interaction: discord.Interaction, sport_key: str = "americanfootball_nfl"):
        await interaction.response.defer(ephemeral=False)
        api_key = os.getenv("ODDS_API_KEY")
        if not api_key:
            await interaction.followup.send("❌ **[LUKE.exe Error]** `ODDS_API_KEY` missing from environment variables.", ephemeral=True)
            return

        url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/scores/?apiKey={api_key}&daysFrom=1"
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status != 200:
                    await interaction.followup.send(f"⚠️ **[LUKE.exe Warning]** Could not fetch live scores for `{sport_key}`.", ephemeral=True)
                    return
                data = await response.json()

        if not data:
            await interaction.followup.send(f"❌ **[LUKE.exe Notice]** No live or recent scores found for `{sport_key}`.", ephemeral=True)
            return

        embed = discord.Embed(
            title="🔴 **LUKE.exe Live Match Scoreboard**",
            description=f"Active tracking feed for `{sport_key}`",
            color=discord.Color.red()
        )

        games_shown = 0
        for match in data:
            home = match.get("home_team")
            away = match.get("away_team")
            completed = match.get("completed", False)
            scores = match.get("scores")
            
            status_label = "🟢 LIVE" if not completed else "🏁 FINAL"
            score_text = "Scores pending..."

            if scores:
                home_score = next((s.get("score") for s in scores if s.get("name") == home), "0")
                away_score = next((s.get("score") for s in scores if s.get("name") == away), "0")
                score_text = f"**{home}**: `{home_score}`\n**{away}**: `{away_score}`"

            embed.add_field(
                name=f"{status_label} | {home} vs {away}",
                value=score_text,
                inline=False
            )
            games_shown += 1
            if games_shown >= 5:
                break

        embed.set_footer(text="LUKE.exe Terminal • Live Score Matrix")
        await interaction.followup.send(embed=embed)

    @bet_group.command(name="early-parlays", description="🎯 Scan upcoming game slates to automatically construct high-value early parlays")
    @app_commands.describe(sport_key="The sport key (e.g., americanfootball_nfl, basketball_nba)", stake="Optional stake amount (default $10)")
    async def earlyparlays(self, interaction: discord.Interaction, sport_key: str = "americanfootball_nfl", stake: float = 10.0):
        await interaction.response.defer(ephemeral=False)
        api_key = os.getenv("ODDS_API_KEY")
        if not api_key:
            await interaction.followup.send("❌ **[LUKE.exe Error]** `ODDS_API_KEY` missing from environment variables.", ephemeral=True)
            return

        url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds/?apiKey={api_key}&regions=us&markets=h2h&oddsFormat=american"
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status != 200:
                    await interaction.followup.send(f"⚠️ **[LUKE.exe Warning]** Could not fetch early slate data for `{sport_key}`.", ephemeral=True)
                    return
                data = await response.json()

        if not data or len(data) < 2:
            await interaction.followup.send(f"❌ **[LUKE.exe Notice]** Not enough games on the early slate for `{sport_key}` to build an accumulator parlay.", ephemeral=True)
            return

        embed = discord.Embed(
            title="🎯 **LUKE.exe Automated Early Slate Parlay**",
            description=f"Engineered multi-leg ticket targeting early value locks for `{sport_key}`",
            color=discord.Color.dark_gold()
        )

        legs = []
        combined_decimal = 1.0

        for match in data[:3]:
            bookmakers = match.get("bookmakers", [])
            if not bookmakers:
                continue
            
            markets = bookmakers[0].get("markets", [])
            for market in markets:
                if market.get("key") == "h2h":
                    outcomes = market.get("outcomes", [])
                    if outcomes:
                        selection = min(outcomes, key=lambda x: x.get("price", 0))
                        dec = self.american_to_decimal(selection["price"])
                        combined_decimal *= dec
                        price_fmt = f"+{selection['price']}" if selection['price'] > 0 else str(selection['price'])
                        legs.append(f"• **{selection['name']}** (`{price_fmt}`)")

        if not legs:
            await interaction.followup.send("❌ **[LUKE.exe Notice]** Failed to assemble valid legs from early markets.", ephemeral=True)
            return

        combined_american = self.decimal_to_american(combined_decimal)
        potential_payout = stake * combined_decimal
        net_profit = potential_payout - stake
        comb_fmt = f"+{combined_american}" if combined_american > 0 else str(combined_american)

        embed.add_field(name="📋 Early Parlay Legs", value="\n".join(legs), inline=False)
        embed.add_field(
            name=f"💰 Projected Ticket Metrics (${stake:,.2f} Stake)",
            value=f"Combined Odds: `{comb_fmt}`\nTotal Payout: **${potential_payout:,.2f}**\nNet Profit: **${net_profit:,.2f}**",
            inline=False
        )
        embed.set_footer(text="LUKE.exe Terminal • Early Slate Engine")
        await interaction.followup.send(embed=embed)

    @bet_group.command(name="today", description="🎲 Scan live global odds, bookmaker spreads, and win probabilities for any team")
    @app_commands.describe(
        sport_key="The sport code (e.g., americanfootball_nfl, soccer_epl, basketball_nba)",
        search_team="Optional: Type any team name (e.g., eagles, ravens, lakers)"
    )
    async def todaysbets(self, interaction: discord.Interaction, sport_key: str = "americanfootball_nfl", search_team: str = None):
        await interaction.response.defer(ephemeral=False)

        api_key = os.getenv("ODDS_API_KEY")
        if not api_key:
            await interaction.followup.send("❌ **[LUKE.exe Error]** `ODDS_API_KEY` is missing from environment variables!", ephemeral=True)
            return

        url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds/?apiKey={api_key}&regions=us&markets=h2h&oddsFormat=american"

        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status != 200:
                    await interaction.followup.send(f"⚠️ **[LUKE.exe Warning]** Could not fetch data for sport key `{sport_key}`.", ephemeral=True)
                    return
                data = await response.json()

        if not data:
            await interaction.followup.send(f"❌ **[LUKE.exe Notice]** No active matches found for `{sport_key}` right now.", ephemeral=True)
            return

        filtered_matches = [
            m for m in data 
            if not search_team or search_team.lower() in m.get("home_team", "").lower() or search_team.lower() in m.get("away_team", "").lower()
        ]

        if not filtered_matches:
            await interaction.followup.send(f"❌ **[LUKE.exe Filter]** No games found matching team filter: **{search_team}**", ephemeral=True)
            return

        chunk_size = 3
        match_chunks = [filtered_matches[i:i + chunk_size] for i in range(0, len(filtered_matches), chunk_size)]
        embeds = []

        for page_num, chunk in enumerate(match_chunks):
            embed = discord.Embed(
                title="🎲 **LUKE.exe Global Sports Intelligence (Moneyline)**",
                description=f"Target League: `{sport_key}` | Filter: `{search_team or 'All Games'}` (Page {page_num + 1}/{len(match_chunks)})",
                color=discord.Color.green()
            )

            for match in chunk:
                home_team = match.get("home_team")
                away_team = match.get("away_team")
                commence_time = match.get("commence_time")
                
                bookmakers = match.get("bookmakers", [])
                breakdown_text = "Market odds pending publication."

                if bookmakers:
                    markets = bookmakers[0].get("markets", [])
                    for market in markets:
                        if market.get("key") == "h2h":
                            outcomes = market.get("outcomes", [])
                            lines = []
                            for outcome in outcomes:
                                name = outcome.get("name")
                                price = outcome.get("price")
                                prob = self.odds_to_probability(price)
                                bar = self.make_progress_bar(prob)
                                price_fmt = f"+{price}" if price > 0 else str(price)
                                lines.append(f"🟢 **{name}** ({price_fmt})\n`[{bar}]` **{prob}%** Win Probability")
                            breakdown_text = "\n".join(lines)

                unix_time = self.datetime_to_unix(commence_time)
                embed.add_field(
                    name=f"🏟️ {home_team} vs {away_team}",
                    value=f"🕒 Starts: <t:{unix_time}:R>\n{breakdown_text}",
                    inline=False
                )

            embed.set_footer(text="LUKE.exe Terminal • Odds aggregated from licensed sportsbooks")
            embeds.append(embed)

        if len(embeds) == 1:
            await interaction.followup.send(embed=embeds[0])
        else:
            view = SportsPaginatorView(embeds)
            await interaction.followup.send(embed=embeds[0], view=view)

    @bet_group.command(name="arbitrage", description="⚡ Scan multiple bookmakers for risk-free arbitrage betting opportunities")
    @app_commands.describe(sport_key="The sport code (e.g., americanfootball_nfl, basketball_nba, soccer_epl)")
    async def arbitrage(self, interaction: discord.Interaction, sport_key: str = "americanfootball_nfl"):
        await interaction.response.defer(ephemeral=False)
        api_key = os.getenv("ODDS_API_KEY")
        if not api_key:
            await interaction.followup.send("❌ **[LUKE.exe Error]** `ODDS_API_KEY` missing from environment variables.", ephemeral=True)
            return

        url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds/?apiKey={api_key}&regions=us&markets=h2h&oddsFormat=american"

        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status != 200:
                    await interaction.followup.send(f"⚠️ **[LUKE.exe Warning]** Could not fetch multi-bookmaker data for `{sport_key}`.", ephemeral=True)
                    return
                data = await response.json()

        if not data:
            await interaction.followup.send(f"❌ **[LUKE.exe Notice]** No active matches found for arbitrage scanning in `{sport_key}`.", ephemeral=True)
            return

        embed = discord.Embed(
            title="⚡ **LUKE.exe Arbitrage & Value Scanner**",
            description=f"Scanning cross-bookmaker lines for `{sport_key}`",
            color=discord.Color.teal()
        )

        arbs_found = 0
        for match in data:
            home_team = match.get("home_team")
            away_team = match.get("away_team")
            bookmakers = match.get("bookmakers", [])
            
            if len(bookmakers) < 2:
                continue

            best_home_price, best_home_book = -999999, ""
            best_away_price, best_away_book = -999999, ""

            for bm in bookmakers:
                bm_title = bm.get("title")
                for market in bm.get("markets", []):
                    if market.get("key") == "h2h":
                        for outcome in market.get("outcomes", []):
                            name, price = outcome.get("name"), outcome.get("price")
                            if name == home_team and price > best_home_price:
                                best_home_price, best_home_book = price, bm_title
                            elif name == away_team and price > best_away_price:
                                best_away_price, best_away_book = price, bm_title

            if best_home_price != -999999 and best_away_price != -999999:
                dec_home = self.american_to_decimal(best_home_price)
                dec_away = self.american_to_decimal(best_away_price)
                implied_prob = (1 / dec_home) + (1 / dec_away)
                
                if implied_prob < 1.0:
                    profit_margin = round((1 - implied_prob) * 100, 2)
                    h_fmt = f"+{best_home_price}" if best_home_price > 0 else str(best_home_price)
                    a_fmt = f"+{best_away_price}" if best_away_price > 0 else str(best_away_price)
                    
                    embed.add_field(
                        name=f"💎 ARB FOUND: {home_team} vs {away_team}",
                        value=f"Profit Margin: **+{profit_margin}%**\n"
                              f"• **{home_team}**: `{h_fmt}` via **{best_home_book}**\n"
                              f"• **{away_team}**: `{a_fmt}` via **{best_away_book}**",
                        inline=False
                    )
                    arbs_found += 1
                    if arbs_found >= 4:
                        break

        if arbs_found == 0:
            embed.add_field(
                name="🔍 Market Status",
                value="No mathematical arbitrage opportunities are currently open across mainstream bookmakers for this league.",
                inline=False
            )

        embed.set_footer(text="LUKE.exe Terminal • Cross-Bookmaker Spread Analysis")
        await interaction.followup.send(embed=embed)

    @bet_group.command(name="value", description="📈 Scan for mathematically positive Expected Value (+EV) betting opportunities")
    @app_commands.describe(sport_key="The sport code (e.g., americanfootball_nfl, basketball_nba)")
    async def valuebets(self, interaction: discord.Interaction, sport_key: str = "americanfootball_nfl"):
        await interaction.response.defer(ephemeral=False)
        api_key = os.getenv("ODDS_API_KEY")
        if not api_key:
            await interaction.followup.send("❌ **[LUKE.exe Error]** `ODDS_API_KEY` missing from environment variables.", ephemeral=True)
            return

        url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds/?apiKey={api_key}&regions=us&markets=h2h&oddsFormat=american"
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status != 200:
                    await interaction.followup.send(f"⚠️ **[LUKE.exe Warning]** Could not fetch market data for `{sport_key}`.", ephemeral=True)
                    return
                data = await response.json()

        if not data:
            await interaction.followup.send(f"❌ **[LUKE.exe Notice]** No active markets found for `{sport_key}`.", ephemeral=True)
            return

        embed = discord.Embed(
            title="📈 **LUKE.exe Positive Expected Value (+EV) Scanner**",
            description=f"Scanning market inefficiencies and soft bookmaker lines for `{sport_key}`",
            color=discord.Color.orange()
        )

        ev_found = 0
        for match in data:
            home_team = match.get("home_team")
            away_team = match.get("away_team")
            bookmakers = match.get("bookmakers", [])
            
            if len(bookmakers) < 3:
                continue

            home_prices = []
            away_prices = []
            bm_lines = []

            for bm in bookmakers:
                bm_title = bm.get("title")
                for market in bm.get("markets", []):
                    if market.get("key") == "h2h":
                        outcomes = market.get("outcomes", [])
                        h_price, a_price = None, None
                        for o in outcomes:
                            if o.get("name") == home_team:
                                h_price = o.get("price")
                            elif o.get("name") == away_team:
                                a_price = o.get("price")
                        if h_price and a_price:
                            home_prices.append(h_price)
                            away_prices.append(a_price)
                            bm_lines.append({"book": bm_title, "home": h_price, "away": a_price})

            if not home_prices or not away_prices:
                continue

            avg_home_dec = sum(self.american_to_decimal(p) for p in home_prices) / len(home_prices)
            consensus_home_prob = (1 / avg_home_dec) * 100

            for line in bm_lines:
                h_dec = self.american_to_decimal(line["home"])
                implied_book_prob = (1 / h_dec) * 100
                
                if implied_book_prob < consensus_home_prob - 2.5: 
                    edge = round(consensus_home_prob - implied_book_prob, 2)
                    h_fmt = f"+{line['home']}" if line['home'] > 0 else str(line['home'])
                    
                    embed.add_field(
                        name=f"🎯 +EV Edge Found: {home_team}",
                        value=f"Bookmaker: **{line['book']}**\n"
                              f"Offered Odds: `{h_fmt}`\n"
                              f"Estimated Edge: **+{edge}%** value over market consensus",
                        inline=False
                    )
                    ev_found += 1
                    break
            if ev_found >= 4:
                break

        if ev_found == 0:
            embed.add_field(
                name="🔍 Market Efficiency Report",
                value="Markets are currently tight. No major pricing discrepancies or soft bookmaker leaks detected.",
                inline=False
            )

        embed.set_footer(text="LUKE.exe Terminal • +EV Mathematical Arbitrage")
        await interaction.followup.send(embed=embed)

    @bet_group.command(name="spreads", description="📊 View point spreads and handicap betting lines for active matches")
    @app_commands.describe(sport_key="The sport code (e.g., americanfootball_nfl, basketball_nba)", search_team="Optional team filter")
    async def spreads(self, interaction: discord.Interaction, sport_key: str = "americanfootball_nfl", search_team: str = None):
        await interaction.response.defer(ephemeral=False)
        api_key = os.getenv("ODDS_API_KEY")
        if not api_key:
            await interaction.followup.send("❌ **[LUKE.exe Error]** `ODDS_API_KEY` missing from environment variables.", ephemeral=True)
            return

        url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds/?apiKey={api_key}&regions=us&markets=spreads&oddsFormat=american"
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status != 200:
                    await interaction.followup.send(f"⚠️ **[LUKE.exe Warning]** Could not fetch spread data for `{sport_key}`.", ephemeral=True)
                    return
                data = await response.json()

        if not data:
            await interaction.followup.send(f"❌ **[LUKE.exe Notice]** No spread markets found for `{sport_key}`.", ephemeral=True)
            return

        filtered_matches = [
            m for m in data 
            if not search_team or search_team.lower() in m.get("home_team", "").lower() or search_team.lower() in m.get("away_team", "").lower()
        ]

        if not filtered_matches:
            await interaction.followup.send(f"❌ **[LUKE.exe Filter]** No spread matches found for team: **{search_team}**", ephemeral=True)
            return

        embed = discord.Embed(
            title="📊 **LUKE.exe Point Spreads Intelligence**",
            description=f"Target League: `{sport_key}` | Market: Point Handicap",
            color=discord.Color.blue()
        )

        for match in filtered_matches[:4]:
            home_team, away_team, commence_time = match.get("home_team"), match.get("away_team"), match.get("commence_time")
            bookmakers, breakdown_text = match.get("bookmakers", []), "Spread lines unavailable."

            if bookmakers:
                for market in bookmakers[0].get("markets", []):
                    if market.get("key") == "spreads":
                        lines = []
                        for outcome in market.get("outcomes", []):
                            name, point, price = outcome.get("name"), outcome.get("point"), outcome.get("price")
                            point_fmt = f"+{point}" if point > 0 else str(point)
                            price_fmt = f"+{price}" if price > 0 else str(price)
                            lines.append(f"📌 **{name}**: Spread `{point_fmt}` ({price_fmt})")
                        breakdown_text = "\n".join(lines)

            unix_time = self.datetime_to_unix(commence_time)
            embed.add_field(name=f"⚖️ {home_team} vs {away_team}", value=f"🕒 Starts: <t:{unix_time}:R>\n{breakdown_text}", inline=False)

        embed.set_footer(text="LUKE.exe Terminal • Point Spread Lines")
        await interaction.followup.send(embed=embed)

    @bet_group.command(name="totals", description="📈 View Over/Under total score lines for upcoming matches")
    @app_commands.describe(sport_key="The sport code", search_team="Optional team filter")
    async def totals(self, interaction: discord.Interaction, sport_key: str = "americanfootball_nfl", search_team: str = None):
        await interaction.response.defer(ephemeral=False)
        api_key = os.getenv("ODDS_API_KEY")
        if not api_key:
            await interaction.followup.send("❌ **[LUKE.exe Error]** `ODDS_API_KEY` missing from environment variables.", ephemeral=True)
            return

        url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds/?apiKey={api_key}&regions=us&markets=totals&oddsFormat=american"
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status != 200:
                    await interaction.followup.send(f"⚠️ **[LUKE.exe Warning]** Could not fetch totals data for `{sport_key}`.", ephemeral=True)
                    return
                data = await response.json()

        if not data:
            await interaction.followup.send(f"❌ **[LUKE.exe Notice]** No total score markets found for `{sport_key}`.", ephemeral=True)
            return

        filtered_matches = [
            m for m in data 
            if not search_team or search_team.lower() in m.get("home_team", "").lower() or search_team.lower() in m.get("away_team", "").lower()
        ]

        if not filtered_matches:
            await interaction.followup.send(f"❌ **[LUKE.exe Filter]** No totals found for team: **{search_team}**", ephemeral=True)
            return

        embed = discord.Embed(
            title="📈 **LUKE.exe Over/Under Totals Intelligence**",
            description=f"Target League: `{sport_key}` | Market: Game Totals",
            color=discord.Color.gold()
        )

        for match in filtered_matches[:4]:
            home_team, away_team, commence_time = match.get("home_team"), match.get("away_team"), match.get("commence_time")
            bookmakers, breakdown_text = match.get("bookmakers", []), "Totals lines unavailable."

            if bookmakers:
                for market in bookmakers[0].get("markets", []):
                    if market.get("key") == "totals":
                        lines = []
                        for outcome in market.get("outcomes", []):
                            name, point, price = outcome.get("name"), outcome.get("point"), outcome.get("price")
                            price_fmt = f"+{price}" if price > 0 else str(price)
                            lines.append(f"🔹 **{name} {point}** ({price_fmt})")
                        breakdown_text = " | ".join(lines)

            unix_time = self.datetime_to_unix(commence_time)
            embed.add_field(name=f"🎯 {home_team} vs {away_team}", value=f"🕒 Starts: <t:{unix_time}:R>\nLines: {breakdown_text}", inline=False)

        embed.set_footer(text="LUKE.exe Terminal • Over/Under Totals")
        await interaction.followup.send(embed=embed)

    @bet_group.command(name="props", description="🏈 Scan live NFL quarterback passing yards and passing touchdowns props")
    @app_commands.describe(player_name="Optional partial QB name")
    async def playerprops(self, interaction: discord.Interaction, player_name: str = None):
        await interaction.response.defer(ephemeral=False)
        api_key = os.getenv("ODDS_API_KEY")
        if not api_key:
            await interaction.followup.send("❌ **[LUKE.exe Error]** `ODDS_API_KEY` missing from environment variables.", ephemeral=True)
            return

        events_url = f"https://api.the-odds-api.com/v4/sports/americanfootball_nfl/events/?apiKey={api_key}"
        async with aiohttp.ClientSession() as session:
            async with session.get(events_url) as resp:
                if resp.status != 200:
                    await interaction.followup.send("⚠️ **[LUKE.exe Warning]** Could not fetch active NFL events for player props.", ephemeral=True)
                    return
                events = await resp.json()

            if not events:
                await interaction.followup.send("❌ **[LUKE.exe Notice]** No active NFL games found for player props right now.", ephemeral=True)
                return

            embed = discord.Embed(
                title="🏈 **LUKE.exe QB Passing Props Intelligence**",
                description="Scanning live passing yards (`player_pass_yds`) & passing TDs (`player_pass_tds`)",
                color=discord.Color.blurple()
            )

            props_found = 0
            for event in events[:3]:
                event_id, home, away = event.get("id"), event.get("home_team"), event.get("away_team")
                props_url = f"https://api.the-odds-api.com/v4/sports/americanfootball_nfl/events/{event_id}/odds?apiKey={api_key}&regions=us&markets=player_pass_yds,player_pass_tds&oddsFormat=american"
                
                async with session.get(props_url) as p_resp:
                    if p_resp.status != 200:
                        continue
                    p_data = await p_resp.json()
                    
                    for bookmaker in p_data.get("bookmakers", []):
                        for market in bookmaker.get("markets", []):
                            m_key = market.get("key")
                            for outcome in market.get("outcomes", []):
                                desc = outcome.get("description", "")
                                if player_name and player_name.lower() not in desc.lower():
                                    continue
                                
                                name, point, price = outcome.get("name"), outcome.get("point"), outcome.get("price")
                                price_fmt = f"+{price}" if price > 0 else str(price)
                                market_label = "Pass Yards" if m_key == "player_pass_yds" else "Pass TDs"
                                
                                embed.add_field(
                                    name=f"👤 {desc} ({market_label})",
                                    value=f"Match: `{home} vs {away}`\nLine: **{name} {point}** | Odds: `{price_fmt}`",
                                    inline=False
                                )
                                props_found += 1
                                if props_found >= 5:
                                    break
                        if props_found >= 5:
                            break

            if props_found == 0:
                await interaction.followup.send("❌ **[LUKE.exe Notice]** No quarterback prop lines found right now.", ephemeral=True)
                return

            embed.set_footer(text="LUKE.exe Terminal • High-Value Player Props")
            await interaction.followup.send(embed=embed)

    @bet_group.command(name="qb-parlay", description="🏈 Generate an advanced stat-based parlay using QB passing/completions/TDs and skill-player yardage")
    @app_commands.describe(team="Type team name (e.g., Packers, Falcons, Chiefs)")
    async def qbparlay(self, interaction: discord.Interaction, team: str):
        await interaction.response.defer(ephemeral=False)
        api_key = os.getenv("ODDS_API_KEY")
        if not api_key:
            await interaction.followup.send("❌ **[LUKE.exe Error]** `ODDS_API_KEY` missing from environment variables.", ephemeral=True)
            return

        events_url = f"https://api.the-odds-api.com/v4/sports/americanfootball_nfl/events/?apiKey={api_key}"
        async with aiohttp.ClientSession() as session:
            async with session.get(events_url) as resp:
                if resp.status != 200:
                    await interaction.followup.send("⚠️ **[LUKE.exe Warning]** Could not fetch active NFL events.", ephemeral=True)
                    return
                events = await resp.json()

            target_event = None
            for event in events:
                if team.lower() in event.get("home_team", "").lower() or team.lower() in event.get("away_team", "").lower():
                    target_event = event
                    break

            if not target_event:
                await interaction.followup.send(f"❌ **[LUKE.exe Notice]** No active matchup found matching team: **{team}**", ephemeral=True)
                return

            event_id = target_event.get("id")
            home = target_event.get("home_team")
            away = target_event.get("away_team")

            markets_str = "player_pass_yds,player_pass_completions,player_pass_tds,player_rec_yds,player_rush_yds"
            props_url = f"https://api.the-odds-api.com/v4/sports/americanfootball_nfl/events/{event_id}/odds?apiKey={api_key}&regions=us&markets={markets_str}&oddsFormat=american"

            async with session.get(props_url) as p_resp:
                if p_resp.status != 200:
                    await interaction.followup.send("⚠️ **[LUKE.exe Warning]** Player prop markets are not published by sportsbooks for this game yet.", ephemeral=True)
                    return
                p_data = await p_resp.json()

            bookmakers = p_data.get("bookmakers", [])
            if not bookmakers:
                await interaction.followup.send(f"❌ **[LUKE.exe Notice]** Prop lines are currently locked for **{home} vs {away}**.", ephemeral=True)
                return

            categorized_props = {
                "player_pass_yds": [],
                "player_pass_completions": [],
                "player_pass_tds": [],
                "player_rec_yds": [],
                "player_rush_yds": []
            }

            for bookmaker in bookmakers:
                for market in bookmaker.get("markets", []):
                    m_key = market.get("key")
                    if m_key in categorized_props:
                        for outcome in market.get("outcomes", []):
                            if outcome.get("name", "").lower() == "over":
                                categorized_props[m_key].append({
                                    "player": outcome.get("description"),
                                    "point": outcome.get("point"),
                                    "price": outcome.get("price"),
                                    "book": bookmaker.get("title")
                                })

            embed = discord.Embed(
                title=f"🏈 **LUKE.exe Stat-Driven Parlay Matrix**",
                description=f"Matchup: **{home} vs {away}**\nCompiled using statistical projection floors.",
                color=discord.Color.purple()
            )

            legs_desc = []
            combined_decimal = 1.0
            stake = 10.0

            labels = {
                "player_pass_yds": "QB Passing Yards",
                "player_pass_completions": "QB Completions",
                "player_pass_tds": "QB Passing TDs",
                "player_rec_yds": "Receiver Yards",
                "player_rush_yds": "Rushing Yards"
            }

            legs_added = 0
            for m_key, label in labels.items():
                items = categorized_props[m_key]
                if items:
                    items = sorted(items, key=lambda x: x.get("point", 999))
                    best_prop = items[0]
                    
                    dec = self.american_to_decimal(best_prop["price"])
                    combined_decimal *= dec
                    price_fmt = f"+{best_prop['price']}" if best_prop['price'] > 0 else str(best_prop['price'])
                    
                    legs_desc.append(f"• **{best_prop['player']}** ({label}): Over **{best_prop['point']}** (`{price_fmt}`) via *{best_prop['book']}*")
                    legs_added += 1

            if legs_added == 0:
                await interaction.followup.send("❌ **[LUKE.exe Notice]** Could not extract valid player prop lines from the API feed yet.", ephemeral=True)
                return

            combined_american = self.decimal_to_american(combined_decimal)
            potential_payout = stake * combined_decimal
            net_profit = potential_payout - stake
            comb_fmt = f"+{combined_american}" if combined_american > 0 else str(combined_american)

            embed.add_field(name="📋 Stat-Optimized Parlay Legs", value="\n".join(legs_desc), inline=False)
            embed.add_field(
                name="💰 Projected Ticket Metrics ($10 Stake)",
                value=f"Combined Odds: `{comb_fmt}`\nTotal Payout: **${potential_payout:.2f}**\nNet Profit: **${net_profit:.2f}**",
                inline=False
            )
            embed.set_footer(text="LUKE.exe Terminal • Multi-Market Stat Engine")
            await interaction.followup.send(embed=embed)

    @bet_group.command(name="parlay", description="🎰 Build a multi-market parlay ticket (Moneyline, Spread, Over/Under Totals) for a specific game")
    @app_commands.describe(
        team1="First team name (e.g., Chiefs)", 
        team2="Second team name (e.g., Ravens)",
        stake="Optional: Enter your custom stake amount (default $10)"
    )
    async def parlay(self, interaction: discord.Interaction, team1: str, team2: str, stake: float = 10.0):
        await interaction.response.defer(ephemeral=False)
        api_key = os.getenv("ODDS_API_KEY")
        if not api_key:
            await interaction.followup.send("❌ **[LUKE.exe Error]** `ODDS_API_KEY` missing from environment variables.", ephemeral=True)
            return

        url = f"https://api.the-odds-api.com/v4/sports/americanfootball_nfl/odds/?apiKey={api_key}&regions=us&markets=h2h,spreads,totals&oddsFormat=american"
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status != 200:
                    await interaction.followup.send("⚠️ **[LUKE.exe Warning]** Could not fetch multi-market game data for parlay generation.", ephemeral=True)
                    return
                data = await response.json()

        if not data:
            await interaction.followup.send("❌ **[LUKE.exe Notice]** No active NFL matches found.", ephemeral=True)
            return

        target_match = None
        for match in data:
            home = match.get("home_team", "").lower()
            away = match.get("away_team", "").lower()
            if (team1.lower() in home or team1.lower() in away) and (team2.lower() in home or team2.lower() in away):
                target_match = match
                break

        if not target_match:
            await interaction.followup.send(f"❌ **[LUKE.exe Notice]** Could not find a matchup featuring both **{team1}** and **{team2}** right now.", ephemeral=True)
            return

        home_team = target_match.get("home_team")
        away_team = target_match.get("away_team")
        bookmakers = target_match.get("bookmakers", [])

        if not bookmakers:
            await interaction.followup.send(f"❌ **[LUKE.exe Notice]** Bookmaker markets are locked for **{home_team} vs {away_team}**.", ephemeral=True)
            return

        primary_bm = bookmakers[0]
        bm_title = primary_bm.get("title")
        markets = primary_bm.get("markets", [])

        h2h_outcomes, spread_outcomes, total_outcomes = [], [], []

        for m in markets:
            m_key = m.get("key")
            if m_key == "h2h":
                h2h_outcomes = m.get("outcomes", [])
            elif m_key == "spreads":
                spread_outcomes = m.get("outcomes", [])
            elif m_key == "totals":
                total_outcomes = m.get("outcomes", [])

        embed = discord.Embed(
            title="🎰 **LUKE.exe Custom Matchup Parlay Matrix**",
            description=f"Matchup: **{home_team} vs {away_team}**\nBookmaker Source: **{bm_title}**",
            color=discord.Color.gold()
        )

        legs = []
        combined_decimal = 1.0

        if h2h_outcomes:
            favored = min(h2h_outcomes, key=lambda x: x.get("price", 0))
            dec = self.american_to_decimal(favored["price"])
            combined_decimal *= dec
            price_fmt = f"+{favored['price']}" if favored['price'] > 0 else str(favored['price'])
            legs.append(f"• **Moneyline**: {favored['name']} (`{price_fmt}`)")

        if spread_outcomes:
            selected_spread = spread_outcomes[0]
            dec = self.american_to_decimal(selected_spread["price"])
            combined_decimal *= dec
            pt = selected_spread.get("point", 0)
            pt_fmt = f"+{pt}" if pt > 0 else str(pt)
            price_fmt = f"+{selected_spread['price']}" if selected_spread['price'] > 0 else str(selected_spread['price'])
            legs.append(f"• **Spread**: {selected_spread['name']} `{pt_fmt}` (`{price_fmt}`)")

        if total_outcomes:
            over_outcome = next((o for o in total_outcomes if o.get("name", "").lower() == "over"), total_outcomes[0])
            dec = self.american_to_decimal(over_outcome["price"])
            combined_decimal *= dec
            price_fmt = f"+{over_outcome['price']}" if over_outcome['price'] > 0 else str(over_outcome['price'])
            legs.append(f"• **Total**: {over_outcome['name']} {over_outcome.get('point')} (`{price_fmt}`)")

        if not legs:
            await interaction.followup.send("❌ **[LUKE.exe Notice]** Could not parse sufficient market outcomes to build a parlay.", ephemeral=True)
            return

        combined_american = self.decimal_to_american(combined_decimal)
        potential_payout = stake * combined_decimal
        net_profit = potential_payout - stake
        comb_fmt = f"+{combined_american}" if combined_american > 0 else str(combined_american)

        embed.add_field(name="📋 Parlay Ticket Legs", value="\n".join(legs), inline=False)
        embed.add_field(
            name=f"💰 Projected Ticket Metrics (${stake:,.2f} Stake)",
            value=f"Combined Odds: `{comb_fmt}`\nTotal Payout: **${potential_payout:,.2f}**\nNet Profit: **${net_profit:,.2f}**",
            inline=False
        )
        embed.set_footer(text="LUKE.exe Terminal • Multi-Leg Matchup Builder")
        await interaction.followup.send(embed=embed)

async def setup(bot):
    await bot.add_cog(SportsBet(bot))