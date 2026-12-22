import discord
from discord.ext import commands, tasks
from discord import app_commands
import random
import json
import os
import asyncio
from datetime import datetime, timedelta
from easy_pil import Editor, Font, load_image_async, Canvas

ECON_FILE = "moderation_data.json"
OWNER_ID = int(os.getenv("OWNER_ID") or 0)  # your Discord user ID, set in .env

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

class ProfileLevel(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.message_cooldowns = {} 
        self.voice_xp_loop.start()

    def cog_unload(self):
        self.voice_xp_loop.cancel()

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
                "inventory": "",
                "last_daily": 0,
                "xp": 0,
                "level": 1,
                "background": "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?q=80&w=1000&auto=format&fit=crop",
                "bar_color": "#5865F2",
                "text_color": "white"
            }
            self.save_data(data)
        
        user_data = data[user_id]
        defaults = {
            "cash": 500, "bank": 0, "bj_wins": 0, "bj_losses": 0, 
            "bj_pushes": 0, "bj_profit": 0, "inventory": "", "last_daily": 0,
            "xp": 0, "level": 1, 
            "background": "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?q=80&w=1000&auto=format&fit=crop",
            "bar_color": "#5865F2", "text_color": "white"
        }
        updated = False
        for k, v in defaults.items():
            if k not in user_data:
                user_data[k] = v
                updated = True

        while user_data["xp"] >= (user_data["level"] * 100):
            user_data["xp"] -= (user_data["level"] * 100)
            user_data["level"] += 1
            updated = True

        if updated:
            self.save_data(data)
            
        return user_data

    def get_global_settings(self):
        data = self.load_data()
        if "_settings" not in data:
            data["_settings"] = {
                "roles": {},
                "role_multipliers": {},
                "double_xp_channel": None
            }
            self.save_data(data)
        return data["_settings"]

    async def check_level_up(self, message_or_member, guild, user_data):
        leveled_up = False
        while user_data["xp"] >= (user_data["level"] * 100):
            user_data["xp"] -= (user_data["level"] * 100)
            user_data["level"] += 1
            leveled_up = True

        if not leveled_up:
            return
            
        data = self.load_data()
        member_id = str(message_or_member.id if hasattr(message_or_member, "id") else message_or_member.author.id)
        if member_id in data:
            data[member_id] = user_data
            self.save_data(data)

        settings = self.get_global_settings()
        role_rewards = settings.get("roles", {})
        current_lvl_str = str(user_data["level"])
        
        member = guild.get_member(int(member_id))
        role_notice = ""
        if member and current_lvl_str in role_rewards:
            role_id = int(role_rewards[current_lvl_str])
            role = guild.get_role(role_id)
            if role:
                try:
                    await member.add_roles(role)
                    role_notice = f"\n🎁 You also unlocked the **{role.name}** role!"
                except Exception:
                    pass

        embed = discord.Embed(
            title="🎉 Level Up!",
            description=f"GG {member.mention if member else 'User'}, you advanced to **Level {user_data['level']}**!{role_notice}",
            color=discord.Color.gold()
        )
        if member:
            embed.set_thumbnail(url=member.display_avatar.url)
        
        if hasattr(message_or_member, "channel"):
            await message_or_member.channel.send(embed=embed)
        else:
            try:
                if guild.system_channel:
                    await guild.system_channel.send(embed=embed)
            except Exception:
                pass

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return

        user_id = message.author.id
        now = datetime.now()

        if user_id in self.message_cooldowns:
            if now < self.message_cooldowns[user_id]:
                return
        self.message_cooldowns[user_id] = now + timedelta(seconds=60)

        user_data = self.get_user(user_id)
        settings = self.get_global_settings()

        base_xp = random.randint(15, 25)
        multiplier = 1.0

        if settings.get("double_xp_channel") == message.channel.id:
            multiplier *= 2.0

        for role in message.author.roles:
            role_mult = settings["role_multipliers"].get(str(role.id))
            if role_mult and role_mult > multiplier:
                multiplier = role_mult

        final_xp = int(base_xp * multiplier)
        user_data["xp"] += final_xp

        data = self.load_data()
        data[str(user_id)] = user_data
        self.save_data(data)

        await self.check_level_up(message, message.guild, user_data)

    @tasks.loop(minutes=2)
    async def voice_xp_loop(self):
        for guild in self.bot.guilds:
            for vc in guild.voice_channels:
                valid_members = [m for m in vc.members if not m.bot and not m.voice.self_deaf]
                if len(valid_members) < 2:
                    continue

                data = self.load_data()
                for member in valid_members:
                    uid = str(member.id)
                    user_data = self.get_user(uid)
                    user_data["xp"] += 15
                    data[uid] = user_data
                    self.save_data(data)
                    await self.check_level_up(member, guild, user_data)

    @voice_xp_loop.before_loop
    async def before_voice_xp(self):
        await self.bot.wait_until_ready()

    # Parent group command: /profile
    profile_group = app_commands.Group(name="profile", description="Citizen profile and level management system")
    admin_group = app_commands.Group(name="admin", parent=profile_group, description="Developer controls for profile and leveling")

    @profile_group.command(name="view", description="View your comprehensive economy and level profile card")
    @app_commands.describe(member="Member to view profile for")
    async def profile_view(self, interaction: discord.Interaction, member: discord.Member = None):
        await interaction.response.defer()
        
        try:
            target = member or interaction.user
            user_data = self.get_user(target.id)

            current_xp = user_data["xp"]
            current_level = user_data["level"]
            required_xp = current_level * 100
            bar_color = user_data.get("bar_color", "#5865F2")
            text_color = user_data.get("text_color", "white")
            bg_url = user_data.get("background", "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?q=80&w=1000&auto=format&fit=crop")

            try:
                import aiohttp
                headers = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
                    "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
                    "Referer": "https://imgur.com/"
                }
                async with aiohttp.ClientSession(headers=headers) as session:
                    async with session.get(bg_url, timeout=6.0) as resp:
                        if resp.status == 200:
                            image_bytes = await resp.read()
                            bg_image = Editor(image_bytes)
                        else:
                            raise Exception(f"HTTP Status {resp.status}")
                background = bg_image.resize((900, 300), crop=True)
            except Exception as e:
                print(f"[Profile BG Warning]: Failed to load background URL '{bg_url}': {e}")
                background = Editor(Canvas((900, 300), color="#2b2d31"))

            try:
                avatar_image = await asyncio.wait_for(
                    load_image_async(str(target.display_avatar.url)), 
                    timeout=3.0
                )
                avatar = Editor(avatar_image).resize((150, 150))
                avatar.circle_image()
                background.paste(avatar.image, (50, 75))
            except Exception as e:
                print(f"[Profile Avatar Warning]: {e}")

            font_large = Font.poppins(size=35, variant="bold")
            font_small = Font.poppins(size=25, variant="regular")

            background.text((230, 80), target.name, font=font_large, color=text_color)
            background.text((230, 130), f"Level: {current_level}    XP: {current_xp}/{required_xp}", font=font_small, color="#cccccc")

            progress_percentage = min(int((current_xp / required_xp) * 100), 100)

            background.bar(
                position=(230, 180), 
                max_width=600, 
                height=35, 
                percentage=100, 
                fill="#111214",
                radius=10
            )

            background.bar(
                position=(230, 180), 
                max_width=600, 
                height=35, 
                percentage=progress_percentage, 
                fill=bar_color,
                radius=10
            )

            if hasattr(background, "image_bytes"):
                img_bytes = background.image_bytes
            else:
                import io
                buffer = io.BytesIO()
                background.image.save(buffer, format="PNG")
                buffer.seek(0)
                img_bytes = buffer.read()

            file = discord.File(fp=img_bytes, filename="profile.png")

            if current_level >= 50:
                tier_title = "👑 Server Legend"
            elif current_level >= 25:
                tier_title = "🔮 Elite Master"
            elif current_level >= 10:
                tier_title = "⚔️ Seasoned Adventurer"
            else:
                tier_title = "🌱 Novice Explorer"

            cash = user_data.get("cash", 0)
            bank = user_data.get("bank", 0)
            net_worth = cash + bank

            if net_worth >= 50000:
                wealth_status = "💎 Billionaire Tycoon"
            elif net_worth >= 15000:
                wealth_status = "🪙 Wealthy Capitalist"
            elif net_worth >= 5000:
                wealth_status = "💵 Comfortable Saver"
            else:
                wealth_status = "🪙 Pocket Change"

            bj_wins = user_data.get("bj_wins", 0)
            bj_losses = user_data.get("bj_losses", 0)
            bj_pushes = user_data.get("bj_pushes", 0)
            bj_profit = user_data.get("bj_profit", 0)

            inv_data = user_data.get("inventory", "")
            if inv_data:
                if isinstance(inv_data, list):
                    items = [str(i).strip() for i in inv_data if str(i).strip()]
                else:
                    items = [i.strip() for i in str(inv_data).split(",") if i.strip()]
                
                item_counts = {}
                for item in items:
                    item_counts[item] = item_counts.get(item, 0) + 1
                
                inv_display = []
                for key, count in item_counts.items():
                    item_info = SPAWN_ITEMS.get(key, {"name": key})
                    name = item_info["name"]
                    inv_display.append(f"{name} x{count}" if count > 1 else name)
                inventory_text = ", ".join(inv_display) if inv_display else "Empty"
            else:
                inventory_text = "Empty"

            joined_at = target.joined_at
            if joined_at:
                delta = datetime.now(joined_at.tzinfo) - joined_at
                years = delta.days // 365
                months = (delta.days % 365) // 30
                days = (delta.days % 365) % 30
                tenure_str = f"{years}y {months}m {days}d" if years > 0 else f"{months}m {days}d" if months > 0 else f"{days} days"
                joined_date_str = joined_at.strftime("%b %d, %Y")
            else:
                tenure_str = "Unknown"
                joined_date_str = "Unknown"

            roles = [r.mention for r in target.roles if r != target.guild.default_role]
            roles_text = ", ".join(roles[:10]) if roles else "None"
            if len(roles) > 10:
                roles_text += f" (+{len(roles) - 10} more)"

            embed = discord.Embed(title=f"✨ Citizen Profile — {target.display_name}", color=target.color)
            embed.set_image(url="attachment://profile.png")
            
            embed.add_field(name="⭐ Rank Progression", value=f"• **Tier:** {tier_title}\n• **Level:** {current_level} *({current_xp}/{required_xp} XP)*", inline=False)
            embed.add_field(name="💳 Finances", value=f"• Wallet: **$ {cash:,}**\n• Bank: **$ {bank:,}**\n• Status: {wealth_status}", inline=True)
            embed.add_field(name="🎲 Blackjack Stats", value=f"• Record: `W:{bj_wins} | L:{bj_losses} | P:{bj_pushes}`\n• Profit: **$ {bj_profit:,}**", inline=True)
            embed.add_field(name="🎒 Inventory Vault", value=inventory_text, inline=False)
            embed.add_field(name="📅 Server Tenure", value=f"• Joined: `{joined_date_str}`\n• Duration: `{tenure_str}`", inline=True)
            embed.add_field(name="🛡️ Active Roles", value=roles_text, inline=False)
            embed.set_footer(text=f"Requested by {interaction.user.name} // System Active", icon_url=interaction.user.display_avatar.url)

            await interaction.followup.send(file=file, embed=embed)

        except Exception as e:
            import traceback
            traceback.print_exc()
            try:
                await interaction.followup.send(f"❌ Error generating profile card: `{e}`", ephemeral=True)
            except Exception:
                pass

    @profile_group.command(name="level", description="View your level progress card with your custom background")
    @app_commands.describe(member="Member to view level card for")
    async def profile_level(self, interaction: discord.Interaction, member: discord.Member = None):
        await interaction.response.defer()
        
        try:
            target = member or interaction.user
            user_data = self.get_user(target.id)

            current_xp = user_data["xp"]
            current_level = user_data["level"]
            required_xp = current_level * 100
            bar_color = user_data.get("bar_color", "#5865F2")
            text_color = user_data.get("text_color", "white")
            bg_url = user_data.get("background", "https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?q=80&w=1000&auto=format&fit=crop")

            try:
                import aiohttp
                headers = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
                    "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
                    "Referer": "https://imgur.com/"
                }
                async with aiohttp.ClientSession(headers=headers) as session:
                    async with session.get(bg_url, timeout=6.0) as resp:
                        if resp.status == 200:
                            image_bytes = await resp.read()
                            bg_image = Editor(image_bytes)
                        else:
                            raise Exception(f"HTTP Status {resp.status}")
                background = bg_image.resize((900, 300), crop=True)
            except Exception as e:
                print(f"[Level BG Warning]: Failed to load background URL '{bg_url}': {e}")
                background = Editor(Canvas((900, 300), color="#2b2d31"))

            try:
                avatar_image = await asyncio.wait_for(
                    load_image_async(str(target.display_avatar.url)), 
                    timeout=3.0
                )
                avatar = Editor(avatar_image).resize((150, 150))
                avatar.circle_image()
                background.paste(avatar.image, (50, 75))
            except Exception as e:
                print(f"[Level Avatar Warning]: {e}")

            font_large = Font.poppins(size=35, variant="bold")
            font_small = Font.poppins(size=25, variant="regular")

            background.text((230, 80), target.name, font=font_large, color=text_color)
            background.text((230, 130), f"Level: {current_level}    XP: {current_xp}/{required_xp}", font=font_small, color="#cccccc")

            progress_percentage = min(int((current_xp / required_xp) * 100), 100)

            background.bar(
                position=(230, 180), 
                max_width=600, 
                height=35, 
                percentage=100, 
                fill="#111214",
                radius=10
            )

            background.bar(
                position=(230, 180), 
                max_width=600, 
                height=35, 
                percentage=progress_percentage, 
                fill=bar_color,
                radius=10
            )

            if hasattr(background, "image_bytes"):
                img_bytes = background.image_bytes
            else:
                import io
                buffer = io.BytesIO()
                background.image.save(buffer, format="PNG")
                buffer.seek(0)
                img_bytes = buffer.read()

            file = discord.File(fp=img_bytes, filename="level.png")

            embed = discord.Embed(title=f"📊 Level Card — {target.display_name}", color=target.color)
            embed.set_image(url="attachment://level.png")
            embed.set_footer(text=f"Requested by {interaction.user.name} // System Active", icon_url=interaction.user.display_avatar.url)

            await interaction.followup.send(file=file, embed=embed)

        except Exception as e:
            import traceback
            traceback.print_exc()
            try:
                await interaction.followup.send(f"❌ Error generating level card: `{e}`", ephemeral=True)
            except Exception:
                pass

    @profile_group.command(name="set-bg", description="Customize your profile card background image URL")
    @app_commands.describe(url="Direct image link (PNG/JPG)")
    async def profile_set_bg(self, interaction: discord.Interaction, url: str):
        user_data = self.get_user(interaction.user.id)
        user_data["background"] = url
        data = self.load_data()
        data[str(interaction.user.id)] = user_data
        self.save_data(data)
        await interaction.response.send_message("🖼️ Successfully updated your profile card background theme!", ephemeral=True)

    @profile_group.command(name="set-color", description="Customize your profile card progress bar color")
    @app_commands.describe(hex_code="Hex code (e.g. #ff0000)")
    async def profile_set_color(self, interaction: discord.Interaction, hex_code: str):
        if not hex_code.startswith("#") or len(hex_code) != 7:
            await interaction.response.send_message("❌ Invalid hex format! Use code like `#5865F2`.", ephemeral=True)
            return
        user_data = self.get_user(interaction.user.id)
        user_data["bar_color"] = hex_code
        data = self.load_data()
        data[str(interaction.user.id)] = user_data
        self.save_data(data)
        await interaction.response.send_message(f"🎨 Successfully updated progress bar color to `{hex_code}`!", ephemeral=True)

    @profile_group.command(name="leaderboard", description="View the server's top level leaderboard")
    async def profile_leaderboard(self, interaction: discord.Interaction):
        data = self.load_data()
        user_entries = [(uid, udata) for uid, udata in data.items() if not uid.startswith("_") and isinstance(udata, dict)]
        
        if not user_entries:
            await interaction.response.send_message("No leveling data recorded yet!", ephemeral=True)
            return

        sorted_users = sorted(
            user_entries,
            key=lambda item: (item[1].get("level", 1), item[1].get("xp", 0)),
            reverse=True
        )[:10]

        embed = discord.Embed(title=f"🏆 Level Leaderboard — {interaction.guild.name}", color=discord.Color.gold())
        description = ""
        for rank_idx, (uid, udata) in enumerate(sorted_users, start=1):
            user = interaction.guild.get_member(int(uid))
            name = user.name if user else f"User ID: {uid}"
            lvl = udata.get("level", 1)
            xp = udata.get("xp", 0)
            medal = "🥇" if rank_idx == 1 else "🥈" if rank_idx == 2 else "🥉" if rank_idx == 3 else f"`#{rank_idx}`"
            description += f"{medal} **{name}** — Level **{lvl}** *({xp} XP)*\n"

        embed.description = description
        await interaction.response.send_message(embed=embed)

    @admin_group.command(name="add-xp", description="[Developer Only] Add custom XP to a user")
    @app_commands.describe(member="Member to add XP to", amount="Amount of XP to add")
    async def admin_add_xp(self, interaction: discord.Interaction, member: discord.Member, amount: int):
        if interaction.user.id != OWNER_ID:
            return await interaction.response.send_message("❌ You do not have permission to use this command.", ephemeral=True)
        
        user_data = self.get_user(member.id)
        user_data["xp"] += amount
        data = self.load_data()
        data[str(member.id)] = user_data
        self.save_data(data)
        await interaction.response.send_message(f"✅ Successfully added `{amount} XP` to {member.mention}.", ephemeral=True)
        await self.check_level_up(member, interaction.guild, user_data)

    @admin_group.command(name="remove-xp", description="[Developer Only] Remove XP from a user")
    @app_commands.describe(member="Member to remove XP from", amount="Amount of XP to remove")
    async def admin_remove_xp(self, interaction: discord.Interaction, member: discord.Member, amount: int):
        if interaction.user.id != OWNER_ID:
            return await interaction.response.send_message("❌ You do not have permission to use this command.", ephemeral=True)
        
        user_data = self.get_user(member.id)
        user_data["xp"] = max(0, user_data["xp"] - amount)
        data = self.load_data()
        data[str(member.id)] = user_data
        self.save_data(data)
        await interaction.response.send_message(f"✅ Successfully removed `{amount} XP` from {member.mention}.", ephemeral=True)

    @admin_group.command(name="set-level", description="[Developer Only] Force set a user's level")
    @app_commands.describe(member="Member to set level for", level="Target level")
    async def admin_set_level(self, interaction: discord.Interaction, member: discord.Member, level: int):
        if interaction.user.id != OWNER_ID:
            return await interaction.response.send_message("❌ You do not have permission to use this command.", ephemeral=True)
        
        user_data = self.get_user(member.id)
        user_data["level"] = max(1, level)
        user_data["xp"] = 0
        data = self.load_data()
        data[str(member.id)] = user_data
        self.save_data(data)
        await interaction.response.send_message(f"✅ Successfully set {member.mention}'s level to **{level}**.", ephemeral=True)

    @admin_group.command(name="set-role-reward", description="[Developer Only] Assign a role reward for hitting a level")
    @app_commands.describe(level="Target level requirement", role="Role to reward")
    async def admin_set_role_reward(self, interaction: discord.Interaction, level: int, role: discord.Role):
        if interaction.user.id != OWNER_ID:
            return await interaction.response.send_message("❌ You do not have permission to use this command.", ephemeral=True)
        
        settings = self.get_global_settings()
        settings["roles"][str(level)] = str(role.id)
        data = self.load_data()
        data["_settings"] = settings
        self.save_data(data)
        await interaction.response.send_message(f"✅ Users will automatically receive the {role.mention} role at **Level {level}**!", ephemeral=True)

    @admin_group.command(name="set-role-multiplier", description="[Developer Only] Give a role a message XP multiplier")
    @app_commands.describe(role="Target role", multiplier="XP multiplier (e.g. 1.5)")
    async def admin_set_role_multiplier(self, interaction: discord.Interaction, role: discord.Role, multiplier: float):
        if interaction.user.id != OWNER_ID:
            return await interaction.response.send_message("❌ You do not have permission to use this command.", ephemeral=True)
        
        settings = self.get_global_settings()
        settings["role_multipliers"][str(role.id)] = multiplier
        data = self.load_data()
        data["_settings"] = settings
        self.save_data(data)
        await interaction.response.send_message(f"⚡ Members with {role.mention} will earn a **{multiplier}x** XP boost on chat messages!", ephemeral=True)

    @admin_group.command(name="set-double-xp-channel", description="[Developer Only] Set a channel with 2x message XP generation")
    @app_commands.describe(channel="Target text channel (leave blank to clear)")
    async def admin_set_double_xp_channel(self, interaction: discord.Interaction, channel: discord.TextChannel = None):
        if interaction.user.id != OWNER_ID:
            return await interaction.response.send_message("❌ You do not have permission to use this command.", ephemeral=True)
        
        settings = self.get_global_settings()
        if channel:
            settings["double_xp_channel"] = channel.id
            msg = f"✅ Double XP zone enabled in {channel.mention}!"
        else:
            settings["double_xp_channel"] = None
            msg = "🚫 Double XP channel has been cleared."
        data = self.load_data()
        data["_settings"] = settings
        self.save_data(data)
        await interaction.response.send_message(msg, ephemeral=True)

async def setup(bot):
    await bot.add_cog(ProfileLevel(bot))