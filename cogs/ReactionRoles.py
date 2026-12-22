import discord
from discord.ext import commands
from discord import app_commands
import json
import os

DATA_FILE = "reaction_roles.json"

def load_rr_data():
    if not os.path.exists(DATA_FILE):
        return {}
    with open(DATA_FILE, "r") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return {}

def save_rr_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)


async def update_panel_embed(guild: discord.Guild, channel_id: int, message_id: str, title: str):
    """Helper to refresh the panel embed description with current role mappings."""
    data = load_rr_data()
    panel_info = data.get(message_id, {})
    roles_map = panel_info.get("roles", {})

    try:
        channel = guild.get_channel(channel_id) or await guild.fetch_channel(channel_id)
        msg = await channel.fetch_message(int(message_id))

        if not roles_map:
            desc = "React to the emojis below to claim or remove roles!"
        else:
            desc = "React to the emojis below to claim or remove roles:\n\n"
            for emoji, r_id in roles_map.items():
                role = guild.get_role(r_id)
                r_mention = role.mention if role else "Deleted Role"
                desc += f"• {emoji} ➔ {r_mention}\n"

        embed = discord.Embed(
            title=title,
            description=desc,
            color=discord.Color.purple()
        )
        embed.set_footer(text="Reaction Roles Panel • Click reactions below")
        await msg.edit(embed=embed)
    except Exception as e:
        print(f"Failed to update panel embed: {e}")


class EmojiInputModal(discord.ui.Modal, title="Set Emoji for Selected Role"):
    emoji = discord.ui.TextInput(
        label="Emoji",
        placeholder="Paste an emoji here (e.g. 🎮, ⭐, 🔥)",
        min_length=1,
        max_length=10,
        required=True
    )

    def __init__(self, message_id: int, role: discord.Role):
        super().__init__()
        self.message_id = str(message_id)
        self.role = role

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        data = load_rr_data()
        if self.message_id not in data:
            return await interaction.followup.send("❌ Configured panel not found in database.", ephemeral=True)

        # Save mapping
        data[self.message_id]["roles"][self.emoji.value] = self.role.id
        save_rr_data(data)

        # Add reaction to message
        channel_id = data[self.message_id]["channel_id"]
        try:
            channel = interaction.guild.get_channel(channel_id) or await interaction.guild.fetch_channel(channel_id)
            msg = await channel.fetch_message(int(self.message_id))
            await msg.add_reaction(self.emoji.value)
        except Exception as e:
            return await interaction.followup.send(f"⚠️ Saved mapping, but failed to react to message: `{e}`", ephemeral=True)

        # Auto-update the embed text
        title = data[self.message_id].get("title", "Role Menu")
        await update_panel_embed(interaction.guild, channel_id, self.message_id, title)

        await interaction.followup.send(f"✅ Bound {self.emoji.value} to **{self.role.name}** and updated the panel!", ephemeral=True)


class CustomRoleSelect(discord.ui.Select):
    def __init__(self, message_id: int, roles_slice: list[discord.Role]):
        options = [
            discord.SelectOption(
                label=role.name,
                value=str(role.id),
                description=f"Role ID: {role.id}"
            )
            for role in roles_slice
        ]

        if not options:
            options = [discord.SelectOption(label="No assignable roles found", value="none")]

        super().__init__(placeholder="Pick a role from this page...", options=options)
        self.message_id = message_id

    async def callback(self, interaction: discord.Interaction):
        if self.values[0] == "none":
            return await interaction.response.send_message("❌ No valid roles available in this server.", ephemeral=True)

        selected_role_id = int(self.values[0])
        selected_role = interaction.guild.get_role(selected_role_id)

        if not selected_role:
            return await interaction.response.send_message("❌ Role not found.", ephemeral=True)

        # Hierarchy check
        if selected_role.position >= interaction.guild.me.top_role.position:
            return await interaction.response.send_message(
                f"❌ I cannot assign **{selected_role.name}**! Drag my bot role above it in **Server Settings -> Roles**.",
                ephemeral=True
            )

        # Open Modal for Emoji input
        await interaction.response.send_modal(EmojiInputModal(self.message_id, selected_role))


class RoleSelectionView(discord.ui.View):
    def __init__(self, message_id: int, guild: discord.Guild, page: int = 0):
        super().__init__(timeout=180)
        self.message_id = message_id
        self.guild = guild
        self.page = page

        # Fetch all non-managed, non-default roles
        self.all_roles = [
            role for role in reversed(guild.roles)
            if not role.is_default() and not role.is_bot_managed()
        ]

        self.page_size = 25
        self.max_pages = max(1, (len(self.all_roles) + self.page_size - 1) // self.page_size)

        # Slice roles for current page
        start_idx = self.page * self.page_size
        end_idx = start_idx + self.page_size
        current_roles = self.all_roles[start_idx:end_idx]

        # Add select menu with current page's roles
        self.add_item(CustomRoleSelect(message_id, current_roles))

        # Disable navigation buttons if at start or end
        self.prev_btn.disabled = (self.page == 0)
        self.next_btn.disabled = (self.page >= self.max_pages - 1)

    @discord.ui.button(label="◀ Previous", style=discord.ButtonStyle.primary, custom_id="rr_prev_page")
    async def prev_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page -= 1
        new_view = RoleSelectionView(self.message_id, self.guild, self.page)
        await interaction.response.edit_message(
            content=f"👇 Choose a role from the dropdown below (Page {self.page + 1}/{self.max_pages}):",
            view=new_view
        )

    @discord.ui.button(label="Next ▶", style=discord.ButtonStyle.primary, custom_id="rr_next_page")
    async def next_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page += 1
        new_view = RoleSelectionView(self.message_id, self.guild, self.page)
        await interaction.response.edit_message(
            content=f"👇 Choose a role from the dropdown below (Page {self.page + 1}/{self.max_pages}):",
            view=new_view
        )


class RRConfigView(discord.ui.View):
    def __init__(self, message_id: int):
        super().__init__(timeout=None)
        self.message_id = message_id

    @discord.ui.button(label="Add Emoji & Role", style=discord.ButtonStyle.success, emoji="➕", custom_id="rr_add_btn")
    async def add_role_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        view = RoleSelectionView(self.message_id, interaction.guild)
        await interaction.response.send_message(
            f"👇 Choose a role from the dropdown below (Page 1/{view.max_pages}):",
            view=view,
            ephemeral=True
        )

    @discord.ui.button(label="View Active Mappings", style=discord.ButtonStyle.secondary, emoji="📋", custom_id="rr_view_btn")
    async def view_roles_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        data = load_rr_data()
        panel_info = data.get(str(self.message_id))

        if not panel_info or not panel_info.get("roles"):
            return await interaction.followup.send("❌ No reaction roles mapped to this panel yet.", ephemeral=True)

        desc = ""
        for emoji, role_id in panel_info["roles"].items():
            role = interaction.guild.get_role(role_id)
            r_name = role.mention if role else "Deleted Role"
            desc += f"• {emoji} ➔ {r_name}\n"

        embed = discord.Embed(
            title="Configured Reaction Roles",
            description=desc,
            color=discord.Color.blue()
        )
        await interaction.followup.send(embed=embed, ephemeral=True)


class ReactionRoles(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # Renamed from "config" to "role-config" to prevent command collision
    config = app_commands.Group(name="role-config", description="Reaction role setup and configuration commands")

    @config.command(name="autorole", description="Create a custom reaction role panel in a channel")
    @app_commands.describe(
        channel="Target channel for the panel",
        title="Title of the embed panel",
        description="Introductory text for the panel"
    )
    @app_commands.checks.has_permissions(administrator=True)
    async def create_autorole_panel(
        self, 
        interaction: discord.Interaction, 
        channel: discord.TextChannel, 
        title: str = "Role Menu", 
        description: str = "React to the emojis below to claim or remove roles!"
    ):
        await interaction.response.defer(ephemeral=True)

        try:
            embed = discord.Embed(
                title=title,
                description=description,
                color=discord.Color.purple()
            )
            embed.set_footer(text="Reaction Roles Panel • Click reactions below")

            panel_msg = await channel.send(embed=embed)

            # Save initial structure
            data = load_rr_data()
            data[str(panel_msg.id)] = {
                "channel_id": channel.id,
                "guild_id": interaction.guild_id,
                "title": title,
                "roles": {}
            }
            save_rr_data(data)

            control_view = RRConfigView(panel_msg.id)
            await interaction.followup.send(
                f"✅ Panel posted in {channel.mention}!\nClick **➕ Add Emoji & Role** below to assign roles to this panel without typing IDs.",
                view=control_view,
                ephemeral=True
            )
        except Exception as e:
            await interaction.followup.send(f"❌ Failed to create panel: `{e}`", ephemeral=True)

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent):
        if payload.user_id == self.bot.user.id or not payload.guild_id:
            return

        data = load_rr_data()
        msg_id = str(payload.message_id)

        if msg_id in data:
            emoji_str = str(payload.emoji)
            roles_map = data[msg_id].get("roles", {})

            if emoji_str in roles_map:
                guild = self.bot.get_guild(payload.guild_id)
                role = guild.get_role(roles_map[emoji_str])
                member = payload.member or await guild.fetch_member(payload.user_id)

                if role and member and not member.bot:
                    try:
                        await member.add_roles(role)
                    except discord.Forbidden:
                        print(f"Missing permissions to assign role {role.name}")

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload: discord.RawReactionActionEvent):
        if payload.user_id == self.bot.user.id or not payload.guild_id:
            return

        data = load_rr_data()
        msg_id = str(payload.message_id)

        if msg_id in data:
            emoji_str = str(payload.emoji)
            roles_map = data[msg_id].get("roles", {})

            if emoji_str in roles_map:
                guild = self.bot.get_guild(payload.guild_id)
                role = guild.get_role(roles_map[emoji_str])
                member = await guild.fetch_member(payload.user_id)

                if role and member and not member.bot:
                    try:
                        await member.remove_roles(role)
                    except discord.Forbidden:
                        print(f"Missing permissions to remove role {role.name}")


async def setup(bot):
    await bot.add_cog(ReactionRoles(bot))