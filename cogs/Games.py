import discord
from discord.ext import commands
from discord import app_commands
import random
import json
import os

ECON_FILE = "moderation_data.json"

class PingPongView(discord.ui.View):
    def __init__(self, player: discord.Member):
        super().__init__(timeout=15.0)
        self.player = player
        self.score = 0
        self.winning_side = random.choice(["left", "right"])

    @discord.ui.button(label="⬅️ Swing Left", style=discord.ButtonStyle.primary)
    async def left_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user != self.player:
            return await interaction.response.send_message("This isn't your match!", ephemeral=True)
        
        if self.winning_side == "left":
            self.score += 1
            self.winning_side = random.choice(["left", "right"])
            await interaction.response.edit_message(content=f"🏓 **Good hit!** The ball came from the left.\nCurrent Rally Score: **{self.score}**")
        else:
            self.stop()
            for child in self.children:
                child.disabled = True
            await interaction.response.edit_message(content=f"❌ **Missed!** The ball came from the right side instead. Final Rally Score: **{self.score}**", view=None)

    @discord.ui.button(label="Swing Right ➡️", style=discord.ButtonStyle.primary)
    async def right_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user != self.player:
            return await interaction.response.send_message("This isn't your match!", ephemeral=True)
        
        if self.winning_side == "right":
            self.score += 1
            self.winning_side = random.choice(["left", "right"])
            await interaction.response.edit_message(content=f"🏓 **Good hit!** The ball came from the right.\nCurrent Rally Score: **{self.score}**")
        else:
            self.stop()
            for child in self.children:
                child.disabled = True
            await interaction.response.edit_message(content=f"❌ **Missed!** The ball came from the left side instead. Final Rally Score: **{self.score}**", view=None)

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True


class HigherLowerView(discord.ui.View):
    def __init__(self, player: discord.Member, current_num: int):
        super().__init__(timeout=20.0)
        self.player = player
        self.current_num = current_num
        self.score = 0

    @discord.ui.button(label="📈 Higher", style=discord.ButtonStyle.success)
    async def higher(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user != self.player:
            return await interaction.response.send_message("This isn't your game!", ephemeral=True)
        
        next_num = random.randint(1, 100)
        if next_num >= self.current_num:
            self.score += 1
            self.current_num = next_num
            await interaction.response.edit_message(content=f"📈 **Correct!** The previous number was lower.\nNew secret number is... **{self.current_num}**?\nMake your next guess! (Streak: **{self.score}**)")
        else:
            self.stop()
            for child in self.children:
                child.disabled = True
            await interaction.response.edit_message(content=f"💥 **Wrong!** The secret number was **{next_num}** (lower than {self.current_num}). Final Streak: **{self.score}**", view=None)

    @discord.ui.button(label="📉 Lower", style=discord.ButtonStyle.danger)
    async def lower(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user != self.player:
            return await interaction.response.send_message("This isn't your game!", ephemeral=True)
        
        next_num = random.randint(1, 100)
        if next_num <= self.current_num:
            self.score += 1
            self.current_num = next_num
            await interaction.response.edit_message(content=f"📉 **Correct!** The previous number was higher.\nNew secret number is... **{self.current_num}**?\nMake your next guess! (Streak: **{self.score}**)")
        else:
            self.stop()
            for child in self.children:
                child.disabled = True
            await interaction.response.edit_message(content=f"💥 **Wrong!** The secret number was **{next_num}** (higher than {self.current_num}). Final Streak: **{self.score}**", view=None)

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True


class RPSView(discord.ui.View):
    def __init__(self, player: discord.Member):
        super().__init__(timeout=15.0)
        self.player = player
        self.choice = None

    @discord.ui.button(label="🪨 Rock", style=discord.ButtonStyle.secondary)
    async def rock(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user != self.player:
            return await interaction.response.send_message("This isn't your game!", ephemeral=True)
        self.choice = "rock"
        self.stop()
        await interaction.response.defer()

    @discord.ui.button(label="📄 Paper", style=discord.ButtonStyle.secondary)
    async def paper(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user != self.player:
            return await interaction.response.send_message("This isn't your game!", ephemeral=True)
        self.choice = "paper"
        self.stop()
        await interaction.response.defer()

    @discord.ui.button(label="✂️ Scissors", style=discord.ButtonStyle.secondary)
    async def scissors(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user != self.player:
            return await interaction.response.send_message("This isn't your game!", ephemeral=True)
        self.choice = "scissors"
        self.stop()
        await interaction.response.defer()


class TriviaView(discord.ui.View):
    def __init__(self, player: discord.Member, correct_answer: str, options: list):
        super().__init__(timeout=15.0)
        self.player = player
        self.correct_answer = correct_answer
        self.value = None

        for opt in options:
            button = discord.ui.Button(label=opt, style=discord.ButtonStyle.primary)
            
            async def button_callback(interaction: discord.Interaction, btn=button, option_text=opt):
                if interaction.user != self.player:
                    return await interaction.response.send_message("This isn't your trivia question!", ephemeral=True)
                
                self.value = (option_text == self.correct_answer)
                self.stop()
                for child in self.children:
                    child.disabled = True
                
                if self.value:
                    await interaction.response.edit_message(content=f"🎉 **Correct!** The answer was **{self.correct_answer}**.", view=None)
                else:
                    await interaction.response.edit_message(content=f"❌ **Incorrect!** The correct answer was **{self.correct_answer}**.", view=None)

            button.callback = button_callback
            self.add_item(button)

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True


class Games(commands.Cog):
    game_group = app_commands.Group(name="game", description="🎮 Quick mini-games", guild_only=True)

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
                "cash": 500, "bank": 0, "bj_wins": 0, "bj_losses": 0, 
                "bj_pushes": 0, "bj_profit": 0, "inventory": "", "last_daily": 0,
                "xp": 0, "level": 1
            }
            self.save_data(data)
        return data[user_id]

    @game_group.command(name="pingpong", description="🏓 Test your reaction speed with an interactive ping pong match")
    async def pingpong(self, interaction: discord.Interaction):
        view = PingPongView(interaction.user)
        await interaction.response.send_message(
            f"🏓 **Ping Pong Match Started!**\nGet ready! The ball is moving... hit it left or right using the buttons below!",
            view=view
        )

    @game_group.command(name="coinflip", description="🪙 Flip a coin and wager your economy cash")
    @app_commands.describe(choice="Choose heads or tails", amount="Amount of cash to wager")
    async def coinflip(self, interaction: discord.Interaction, choice: str, amount: int):
        choice = choice.lower()
        if choice not in ["heads", "tails"]:
            return await interaction.response.send_message("❌ Please choose either `heads` or `tails`!", ephemeral=True)
        
        if amount <= 0:
            return await interaction.response.send_message("❌ Wager amount must be greater than zero!", ephemeral=True)

        user_data = self.get_user(interaction.user.id)
        if user_data["cash"] < amount:
            return await interaction.response.send_message("❌ You don't have enough cash in your wallet for that wager!", ephemeral=True)

        outcome = random.choice(["heads", "tails"])
        data = self.load_data()
        user_id_str = str(interaction.user.id)

        if choice == outcome:
            user_data["cash"] += amount
            data[user_id_str] = user_data
            self.save_data(data)
            embed = discord.Embed(title="🪙 Coinflip — Victory!", description=f"The coin landed on **{outcome}**! You doubled your bet and won **${amount:,}**!", color=discord.Color.green())
        else:
            user_data["cash"] -= amount
            data[user_id_str] = user_data
            self.save_data(data)
            embed = discord.Embed(title="🪙 Coinflip — Defeat", description=f"The coin landed on **{outcome}**! You lost your wager of **${amount:,}**.", color=discord.Color.red())

        await interaction.response.send_message(embed=embed)

    @game_group.command(name="higherlower", description="🔢 Guess if the next secret number is higher or lower")
    async def higherlower(self, interaction: discord.Interaction):
        start_num = random.randint(20, 80)
        view = HigherLowerView(interaction.user, start_num)
        await interaction.response.send_message(
            f"🔢 **Higher or Lower Game**\nThe starting number is **{start_num}**.\nWill the next secret number be higher or lower?",
            view=view
        )

    @game_group.command(name="rps", description="✂️ Play Rock, Paper, Scissors against LUKE.exe")
    async def rps(self, interaction: discord.Interaction):
        view = RPSView(interaction.user)
        await interaction.response.send_message("✂️ Choose your weapon using the buttons below:", view=view, ephemeral=True)
        
        timed_out = await view.wait()
        if timed_out or not view.choice:
            return

        bot_move = random.choice(["rock", "paper", "scissors"])
        user_move = view.choice

        emojis = {"rock": "🪨 Rock", "paper": "📄 Paper", "scissors": "✂️ Scissors"}

        if user_move == bot_move:
            result_text = "🤝 It's a tie!"
            color = discord.Color.gold()
        elif (
            (user_move == "rock" and bot_move == "scissors") or
            (user_move == "paper" and bot_move == "rock") or
            (user_move == "scissors" and bot_move == "paper")
        ):
            result_text = "🎉 **You win!**"
            color = discord.Color.green()
        else:
            result_text = "💀 **LUKE.exe wins!**"
            color = discord.Color.red()

        embed = discord.Embed(title="🎮 Rock, Paper, Scissors", color=color)
        embed.add_field(name="Your Move", value=emojis[user_move], inline=True)
        embed.add_field(name="Bot's Move", value=emojis[bot_move], inline=True)
        embed.add_field(name="Result", value=result_text, inline=False)

        await interaction.followup.send(embed=embed)

    @game_group.command(name="slots", description="🎰 Spin the virtual slot machine and test your luck")
    @app_commands.describe(amount="Amount of cash to wager")
    async def slots(self, interaction: discord.Interaction, amount: int):
        if amount <= 0:
            return await interaction.response.send_message("❌ Wager amount must be greater than zero!", ephemeral=True)

        user_data = self.get_user(interaction.user.id)
        if user_data["cash"] < amount:
            return await interaction.response.send_message("❌ You don't have enough cash in your wallet for that spin!", ephemeral=True)

        icons = ["🍒", "🍋", "🍊", "🔔", "💎", " 7️⃣ "]
        spin1 = random.choice(icons)
        spin2 = random.choice(icons)
        spin3 = random.choice(icons)

        data = self.load_data()
        user_id_str = str(interaction.user.id)

        if spin1 == spin2 == spin3:
            payout = amount * 5
            user_data["cash"] += payout
            result = f"🎰 **JACKPOT!** All three matched! You won **${payout:,}**!"
            color = discord.Color.gold()
        elif spin1 == spin2 or spin2 == spin3 or spin1 == spin3:
            payout = amount * 2
            user_data["cash"] += payout
            result = f"✨ **Small Win!** Two matched! You won **${payout:,}**!"
            color = discord.Color.green()
        else:
            user_data["cash"] -= amount
            result = f"❌ **You lost!** Better luck next spin."
            color = discord.Color.red()

        data[user_id_str] = user_data
        self.save_data(data)

        embed = discord.Embed(title="🎰 LUKE.exe Slot Machine", description=f"[{spin1} | {spin2} | {spin3}]\n\n{result}", color=color)
        await interaction.response.send_message(embed=embed)

    @game_group.command(name="trivia", description="🧠 Answer a quick trivia question")
    async def trivia(self, interaction: discord.Interaction):
        questions = [
            {"q": "What is the capital city of Australia?", "correct": "Canberra", "opts": ["Sydney", "Melbourne", "Canberra", "Brisbane"]},
            {"q": "Which programming language was this bot built with?", "correct": "Python", "opts": ["JavaScript", "Python", "C++", "Ruby"]},
            {"q": "What planet is known as the Red Planet?", "correct": "Mars", "opts": ["Venus", "Mars", "Jupiter", "Saturn"]},
            {"q": "Which chemical element has the symbol 'Au'?", "correct": "Gold", "opts": ["Silver", "Gold", "Copper", "Argon"]}
        ]
        q_data = random.choice(questions)
        options = q_data["opts"]
        random.shuffle(options)

        view = TriviaView(interaction.user, q_data["correct"], options)
        embed = discord.Embed(title="🧠 LUKE.exe Trivia Challenge", description=q_data["q"], color=discord.Color.blurple())
        
        await interaction.response.send_message(embed=embed, view=view)

async def setup(bot):
    await bot.add_cog(Games(bot))