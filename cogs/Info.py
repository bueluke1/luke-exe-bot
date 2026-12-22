import discord
from discord.ext import commands
from discord import app_commands

class Info(commands.Cog):
    info_group = app_commands.Group(name="info", description="ℹ️ Server and user info", guild_only=True)

    def __init__(self, bot):
        self.bot = bot

    @info_group.command(name="server", description="📊 View detailed information about this server")
    async def serverinfo(self, interaction: discord.Interaction):
        guild = interaction.guild
        embed = discord.Embed(
            title=f"📊 {guild.name} Server Information",
            color=discord.Color.blue()
        )
        if guild.icon:
            embed.set_thumbnail(url=guild.icon.url)
            
        embed.add_field(name="Owner", value=guild.owner.mention, inline=True)
        embed.add_field(name="Server ID", value=guild.id, inline=True)
        embed.add_field(name="Created On", value=guild.created_at.strftime("%b %d, %Y"), inline=True)
        embed.add_field(name="Member Count", value=guild.member_count, inline=True)
        embed.add_field(name="Roles", value=len(guild.roles), inline=True)
        embed.add_field(name="Channels", value=len(guild.channels), inline=True)
        
        embed.set_footer(text=f"Requested by {interaction.user}", icon_url=interaction.user.display_avatar.url)
        await interaction.response.send_message(embed=embed)

    @info_group.command(name="user", description="👤 View information about yourself or another user")
    @app_commands.describe(member="The member you want to check (leave blank for yourself)")
    async def userinfo(self, interaction: discord.Interaction, member: discord.Member = None):
        target = member or interaction.user
        roles = [role.mention for role in target.roles if role != interaction.guild.default_role]
        role_string = ", ".join(roles) if roles else "None"

        embed = discord.Embed(
            title=f"👤 User Info - {target.name}",
            color=target.color
        )
        embed.set_thumbnail(url=target.display_avatar.url)
        
        embed.add_field(name="Username", value=target.mention, inline=True)
        embed.add_field(name="User ID", value=target.id, inline=True)
        embed.add_field(name="Joined Server", value=target.joined_at.strftime("%b %d, %Y") if target.joined_at else "Unknown", inline=True)
        embed.add_field(name="Account Created", value=target.created_at.strftime("%b %d, %Y"), inline=True)
        embed.add_field(name=f"Roles [{len(roles)}]", value=role_string if len(role_string) <= 1024 else "Too many roles to display", inline=False)
        
        embed.set_footer(text=f"Requested by {interaction.user}", icon_url=interaction.user.display_avatar.url)
        await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(Info(bot))