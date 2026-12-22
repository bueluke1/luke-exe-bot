"""Passive XP for hanging out in voice, added to the same levels /profile shows."""

from discord.ext import commands, tasks

VOICE_XP_PER_MINUTE = 15


class VcXP(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.voice_xp_loop.start()

    def cog_unload(self):
        self.voice_xp_loop.cancel()

    @tasks.loop(minutes=1.0)
    async def voice_xp_loop(self):
        profile = self.bot.get_cog("ProfileLevel")
        if profile is None:
            return
        for guild in self.bot.guilds:
            for channel in guild.voice_channels:
                if guild.afk_channel and channel.id == guild.afk_channel.id:
                    continue
                # Real people who can actually hear each other; no farming alone or deafened.
                active = [m for m in channel.members
                          if not m.bot and not (m.voice and (m.voice.self_deaf or m.voice.deaf))]
                if len(active) < 2:
                    continue
                for member in active:
                    try:
                        user_data = profile.get_user(member.id)
                        user_data["xp"] += VOICE_XP_PER_MINUTE
                        data = profile.load_data()
                        data[str(member.id)] = user_data
                        profile.save_data(data)
                        await profile.check_level_up(member, guild, user_data)
                    except Exception as e:
                        print(f"[VcXP] couldn't give voice XP to {member}: {e}")

    @voice_xp_loop.before_loop
    async def before_voice_xp(self):
        await self.bot.wait_until_ready()


async def setup(bot):
    await bot.add_cog(VcXP(bot))
