# LUKE.EXE

![LUKE.EXE banner](branding/luke-exe-banner.png)

A Discord bot built by [bueluke](https://github.com/bueluke1) with Python and discord.py. It runs the EXE Games community server.

## What it does

- **Casino:** red-felt blackjack drawn as an image, plus other mini-games and sports betting with play money
- **Economy:** wallet, bank, shop, daily rewards, crypto market, pets, crime, bounties and quests
- **Server tools:** moderation, automod, tickets, reaction roles, welcome messages, giveaways and polls
- **Social:** profiles, reputation, achievements, AFK and voice levels
- **Extras:** AI chat, weather, news, translation and reminders

## Setup

1. Install Python 3.11 or newer.
2. Create a bot in the [Discord Developer Portal](https://discord.com/developers/applications) and turn on the **Server Members** and **Message Content** intents.
3. Install the packages: `pip install -r requirements.txt`
4. Copy `.env.example` to `.env` and add your bot token. The other settings are optional.
5. Run `python Main.py`, or `run.bat` on Windows.

On a Raspberry Pi, copy the folder over with your `.env` in it and run `bash setup_pi.sh`. It installs everything and starts the bot on boot.

## License

[MIT](LICENSE). The DejaVu fonts in `assets/fonts` have their own [license](https://dejavu-fonts.github.io/License.html).
