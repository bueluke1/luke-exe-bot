import discord
from discord.ext import commands
from discord import app_commands
import json
import os

VOICE_DATA_FILE = "voice_data.json"

class VoiceMaster(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        # Track active dynamic channels: {channel_id: owner_id}
        self.active_channels = {}

    def load_data(self):
        if os.path.exists(VOICE_DATA_FILE):
            try:
                with open(VOICE_DATA_FILE, "r") as f:
                    return json.load(f)
            except json.JSONDecodeError:
                return {}
        return {}

    def save_data(self, data):
        with open(VOICE_DATA_FILE, "w") as f:
            json.dump(data, f, indent=4)

    @app_commands.command(name="vc-setup", description="[Admin] Set up the Join-to-Create dynamic voice channel system")
    @app_commands.default_permissions(administrator=True)
    async def vc_setup(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        guild = interaction.guild

        try:
            category = interaction.channel.category
            hub_channel = await guild.create_voice_channel(
                name="➕ Join to Create",
                category=category,
                reason=f"Requested by {interaction.user} for LUKE.exe VoiceMaster"
            )

            data = self.load_data()
            data[str(guild.id)] = {"hub_id": hub_channel.id}
            self.save_data(data)

            print(f"[LUKE.exe] 🔊 VoiceMaster hub created in {guild.name} (ID: {hub_channel.id})")
            await interaction.followup.send(f"✅ VoiceMaster initialized! Users can now join **{hub_channel.name}** to spawn their own private rooms.", ephemeral=True)
        
        except Exception as e:
            await interaction.followup.send("❌ Failed to create voice hub. Make sure I have 'Manage Channels' permissions!", ephemeral=True)
            print(f"[LUKE.exe Error] vc-setup failed: {e}")

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        guild = member.guild
        data = self.load_data()
        guild_id = str(guild.id)

        if guild_id not in data:
            return

        hub_id = data[guild_id].get("hub_id")

        # 1. User joined the "Join to Create" hub channel
        if after.channel and after.channel.id == hub_id:
            category = after.channel.category
            room_name = f"🔊 {member.display_name}'s Room"

            overwrites = {
                guild.default_role: discord.PermissionOverwrite(connect=True, speak=True),
                member: discord.PermissionOverwrite(manage_channels=True, move_members=True, mute_members=True)
            }

            try:
                new_channel = await guild.create_voice_channel(
                    name=room_name,
                    category=category,
                    overwrites=overwrites,
                    reason=f"Dynamic voice room for {member}"
                )

                await member.move_to(new_channel)
                self.active_channels[new_channel.id] = member.id
                print(f"[LUKE.exe] 🔊 Created dynamic VC '{room_name}' for {member} in {guild.name}")

            except Exception as e:
                print(f"[LUKE.exe Error] Failed to create dynamic voice channel: {e}")

        # 2. User left a channel - check if it's an empty dynamic channel that needs deletion
        if before.channel and before.channel.id in self.active_channels:
            if len(before.channel.members) == 0:
                channel_name = before.channel.name
                try:
                    await before.channel.delete(reason="LUKE.exe VoiceMaster: Room empty cleanup")
                    del self.active_channels[before.channel.id]
                    print(f"[LUKE.exe] 🗑️ Cleaned up empty dynamic voice room: '{channel_name}'")
                except Exception as e:
                    print(f"[LUKE.exe Error] Failed to delete empty voice channel: {e}")

async def setup(bot):
    await bot.add_cog(VoiceMaster(bot))