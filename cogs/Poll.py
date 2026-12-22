import discord
from discord.ext import commands
from discord import app_commands

class PollView(discord.ui.View):
    def __init__(self, options):
        super().__init__(timeout=None)
        self.votes = {i: set() for i in range(len(options))}
        self.options = options

        for idx, option in enumerate(options):
            btn = discord.ui.Button(
                label=option[:80], 
                style=discord.ButtonStyle.secondary, 
                custom_id=f"poll_opt_{idx}"
            )
            btn.callback = self.create_callback(idx)
            self.add_item(btn)

    def create_callback(self, idx):
        async def button_callback(interaction: discord.Interaction):
            user_id = interaction.user.id
            
            # Remove user from all other options (single choice voting)
            for opt_idx, voters in self.votes.items():
                if user_id in voters:
                    voters.remove(user_id)

            # Add vote to selected option
            self.votes[idx].add(user_id)

            # Rebuild embed description with updated vote counts
            embed = interaction.message.embeds[0]
            total_votes = sum(len(v) for v in self.votes.values())
            
            new_desc = ""
            for o_idx, opt_text in enumerate(self.options):
                count = len(self.votes[o_idx])
                pct = int((count / total_votes * 100)) if total_votes > 0 else 0
                bar = "█" * (pct // 10) + "░" * (10 - (pct // 10))
                new_desc += f"**{o_idx + 1}. {opt_text}**\n`[{bar}]` {count} vote(s) — {pct}%\n\n"

            embed.description = new_desc
            embed.set_footer(text=f"Total Votes: {total_votes} • Interactive Poll")
            
            await interaction.response.edit_message(embed=embed, view=self)
            
        return button_callback

class Poll(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="poll", description="📊 Create an interactive vote poll with buttons")
    @app_commands.describe(
        question="The main question or topic of the poll",
        option1="First choice option",
        option2="Second choice option",
        option3="Third option (optional)",
        option4="Fourth option (optional)"
    )
    async def poll(self, interaction: discord.Interaction, question: str, option1: str, option2: str, option3: str = None, option4: str = None):
        options = [option1, option2]
        if option3:
            options.append(option3)
        if option4:
            options.append(option4)

        description = ""
        for idx, opt in enumerate(options):
            description += f"**{idx + 1}. {opt}**\n`[░░░░░░░░░░]` 0 vote(s) — 0%\n\n"

        embed = discord.Embed(
            title=f"📊 **Poll:** {question}",
            description=description,
            color=discord.Color.blurple()
        )
        embed.set_footer(text=f"Hosted by {interaction.user.name} • Total Votes: 0")

        view = PollView(options)
        await interaction.response.send_message(embed=embed, view=view)

async def setup(bot):
    await bot.add_cog(Poll(bot))