import os
import sys
import asyncio
from cogs.Activities import statuses
import random
import platform
import time
import psutil
import logging
import json
from datetime import datetime
import discord
from discord.ext import commands, tasks
from discord import app_commands
from dotenv import load_dotenv
from colorama import init, Fore, Style

# Import ReactionRoles configuration view for persistent listener registration on startup
try:
    from cogs.ReactionRoles import RRConfigView, DATA_FILE as RR_DATA_FILE
except ImportError:
    RRConfigView = None
    RR_DATA_FILE = "reaction_roles.json"

# Initialize colorama for cross-platform terminal colors
init(autoreset=True)

# Always run from the bot's own folder so data files are found, wherever it's started from.
os.chdir(os.path.dirname(os.path.abspath(__file__)))
load_dotenv()

# Setup Persistent Audit Logger
logging.basicConfig(
    filename="matrix_audit.log",
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents)

# Global tracking variables
START_TIME = time.time()
TOTAL_COMMANDS_RUN = 0
PACKET_COUNTER = 0

# Terminal Base Colors
GREEN = "\033[38;5;46m"            # Terminal Green
WHITE = "\033[97m"                 # Crisp White
CYAN = "\033[38;5;51m"             # Neon Cyan
MAGENTA = "\033[38;5;201m"         # Electric Magenta
YELLOW = "\033[38;5;226m"          # Bright Yellow
BLUE = "\033[38;5;39m"             # Electric Blue
LAVA_RED = "\033[38;5;196m"        # Emergency Lava Red

# Fixed ASCII Art Banner spelling LUKE.EXE
ASCII_BANNER = f"""{CYAN}{Style.BRIGHT}
  ██      ██    ██ ██    ██ ███████        ███████ ██    ██ ███████ 
  ██      ██    ██ ██   ██   ██            ██    ██   ██  ██      
  ██      ██    ██ █████     █████         █████   ███     █████   
  ██      ██    ██ ██  ██    ██            ██    ██   ██  ██      
  ███████  ██████  ██    ██ ███████        ███████ ██    ██ ███████ 
{Fore.RESET}{YELLOW}  [ SYSTEM CORE: OVERCLOCKED ]{Fore.RESET} — {MAGENTA}[ MATRIX PROTOCOL: v4.8 ]{Fore.RESET} — {GREEN}[GRID ACTIVE]{Fore.RESET}
"""

def log_net(text):
    print(f"{CYAN}{Style.BRIGHT}[MATRIX NET]{Fore.RESET} {text}")
    logging.info(f"[MATRIX NET] {text}")

def log_success(text):
    print(f"{GREEN}{Style.BRIGHT}[SYS ACCESS]{Fore.RESET} {text}")
    logging.info(f"[SYS ACCESS] {text}")

def log_warn(text):
    print(f"{YELLOW}{Style.BRIGHT}[SYS WARN]{Fore.RESET} {text}")
    logging.warning(f"[SYS WARN] {text}")

def log_error(text):
    print(f"{LAVA_RED}{Style.BRIGHT}[SYS BREACH]{Fore.RESET} {text}")
    logging.error(f"[SYS BREACH] {text}")

def log_command(user, command_name, guild):
    global TOTAL_COMMANDS_RUN
    TOTAL_COMMANDS_RUN += 1
    t_str = datetime.now().strftime("%H:%M:%S")
    msg = f"({t_str}) @{user} invoked vector /{command_name} inside {{Sector: {guild}}}"
    print(f"{CYAN}[AUDIT LOG] {Fore.RESET}{msg}")
    logging.info(f"[AUDIT LOG] {msg}")

async def cinematic_boot_sequence():
    """Simulates an elite hacker system initialization with a matrix hex-dump effect."""
    if sys.stdout.isatty():
        os.system('cls' if os.name == 'nt' else 'clear')
    print(f"\033[38;5;220m{Style.BRIGHT}\n⚡ INITIALIZING LUKE.EXE QUANTUM KERNEL BOOT...\n{Fore.RESET}")
    
    for _ in range(3):
        hex_stream = "".join([random.choice("0123456789ABCDEF") for _ in range(55)])
        sys.stdout.write(f"{CYAN}[HEX_STREAM] 0x{hex_stream}\r{Fore.RESET}")
        sys.stdout.flush()
        await asyncio.sleep(0.08)
    print()

    boot_logs = [
        ("MOUNTING ENCRYPTED VIRTUAL FILESYSTEM", "OK [ /dev/nvme0n1p2 ]"),
        ("DECRYPTING NEURAL MATRIX CORES", "SUCCESS [ 64/64 NODES ]"),
        ("BYPASSING FIREWALL PROXY VECTORS", "SECURE [ ROUTE: FREDERICK_SEC_01 ]"),
        ("ALLOCATING DYNAMIC HEAP MEMORY", f"OK [ {random.randint(2048, 8192)}MB QUANTUM ALLOCATED ]"),
        ("ESTABLISHING SECURE WEBSOCKET TUNNEL", "CONNECTED [ DISCORD GATEWAY API ]"),
        ("LOADING CASINO, ECONOMY & AI MODULES", "VERIFIED [ HASH 0x9AF4OK ]"),
        ("SYNCHRONIZING DADDY LUKE 💎 ROOT PRIVILEGES", "ROOT ACCESS GRANTED")
    ]
    
    for task, status in boot_logs:
        sys.stdout.write(f"\033[38;5;220m[BOOT] {Fore.RESET}Initializing {task}...")
        sys.stdout.flush()
        await asyncio.sleep(random.uniform(0.12, 0.25))
        print(f"\r\033[38;5;220m[BOOT] {Fore.RESET}Initializing {task}... {GREEN}[ {status} ]{Fore.RESET}")
    
    print(f"\n{CYAN}═════════════════════════════════════════════════════════════════════════{Fore.RESET}")
    await asyncio.sleep(0.4)
    if sys.stdout.isatty():
        os.system('cls' if os.name == 'nt' else 'clear')

@tasks.loop(seconds=60.0)
async def live_telemetry_loop():
    """Updates and prints the live terminal telemetry block every 10 seconds with dynamic hardware warnings."""
    global PACKET_COUNTER
    total_users = sum(g.member_count for g in bot.guilds) if bot.guilds else 0
    total_servers = len(bot.guilds) if bot.guilds else 0
    latency_ms = round(bot.latency * 1000) if bot.latency and bot.latency != float("inf") else 0
    
    uptime_seconds = int(time.time() - START_TIME)
    hours, remainder = divmod(uptime_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    uptime_str = f"{hours}h {minutes}m {seconds}s"
    
    cpu_usage = psutil.cpu_percent(interval=None)
    ram = psutil.virtual_memory()
    ram_usage = ram.percent
    disk = psutil.disk_usage('/')
    disk_free_gb = round(disk.free / (1024**3), 1)
    
    cpu_color = LAVA_RED if cpu_usage > 85.0 else GREEN
    ram_color = LAVA_RED if ram_usage > 85.0 else GREEN

    print(f"""{CYAN}{Style.BRIGHT}
    ╔═══════════════════════════════════════════════════════════════════════╗
    ║  [{GREEN}STATUS: ONLINE{CYAN}]  {YELLOW}MAINFRAME FULLY SYNCED & OPERATIONAL         ║
    ║  ╠═══════════════════════════════════════════════════════════════════╣
    ║  {GREEN}[TELEMETRY]{WHITE} Connected Sectors:     {str(total_servers).ljust(33)}{CYAN}║
    ║  {GREEN}[TELEMETRY]{WHITE} Total Network Units: {str(total_users).ljust(33)}{CYAN}║
    ║  {GREEN}[TELEMETRY]{WHITE} Gateway Latency:       {(str(latency_ms) + 'ms').ljust(33)}{CYAN}║
    ║  {GREEN}[TELEMETRY]{WHITE} System Uptime:         {uptime_str.ljust(33)}{CYAN}║
    ║  {GREEN}[TELEMETRY]{WHITE} Commands Processed:    {str(TOTAL_COMMANDS_RUN).ljust(33)}{CYAN}║
    ║  {GREEN}[TELEMETRY]{WHITE} Packet Stream Count: {str(PACKET_COUNTER).ljust(33)}{CYAN}║
    ║  {GREEN}[TELEMETRY]{WHITE} Hardware Load | CPU: {cpu_color}{str(cpu_usage)}%{WHITE} | RAM: {ram_color}{str(ram_usage)}%{WHITE} | Free: {disk_free_gb}GB {CYAN}║
    ║  ╠═══════════════════════════════════════════════════════════════════╣
    ║  {MAGENTA}[LISTENING]{WHITE} Quantum intelligence nodes pulsing under Daddy Luke's command... ║
    ╚═══════════════════════════════════════════════════════════════════════╝{Fore.RESET}""")

@tasks.loop(seconds=30.0)
async def status_rotation_loop():
    current_status = random.choice(statuses)
    await bot.change_presence(activity=current_status)

@bot.event
async def on_socket_raw_receive(msg):
    global PACKET_COUNTER
    PACKET_COUNTER += 1

async def terminal_command_listener():
    await bot.wait_until_ready()
    loop = asyncio.get_event_loop()
    
    print(f"\n{GREEN}[CLI ACTIVE] Terminal control prompt online. Type 'help' for commands.{Fore.RESET}\n")
    
    while not bot.is_closed():
        try:
            line = await loop.run_in_executor(None, sys.stdin.readline)
            if line == "":
                # No keyboard attached (hosting panels): stop listening instead of spinning the CPU.
                log_net("No terminal input available; console commands disabled.")
                break
            cmd = line.strip()
            
            if not cmd:
                continue
            
            parts = cmd.split(" ", 1)
            action = parts[0].lower()
            args = parts[1] if len(parts) > 1 else ""
            
            if action == "shutdown":
                log_warn("Initiating manual terminal shutdown sequence...")
                await bot.close()
                break
                
            elif action == "broadcast":
                if not args:
                    print(f"{YELLOW}[CLI] Error: Provide a message to broadcast.{Fore.RESET}")
                    continue
                count = 0
                for guild in bot.guilds:
                    target_channel = next((ch for ch in guild.text_channels if ch.permissions_for(guild.me).send_messages), None)
                    if target_channel:
                        try:
                            embed = discord.Embed(
                                title="⚡ MAINFRAME BROADCAST NOTICE",
                                description=args,
                                color=0x00FF00
                            )
                            embed.set_footer(text="Authorized by Daddy Luke 💎")
                            await target_channel.send(embed=embed)
                            count += 1
                        except Exception:
                            pass
                print(f"{GREEN}[CLI] Broadcast successfully transmitted to {count} active sectors.{Fore.RESET}")
                
            elif action == "reload":
                if not args:
                    print(f"{YELLOW}[CLI] Error: Specify a cog to reload.{Fore.RESET}")
                    continue
                cog_name = args if args.startswith("cogs.") else f"cogs.{args.capitalize()}"
                try:
                    await bot.reload_extension(cog_name)
                    print(f"{GREEN}[CLI] Successfully reloaded module: {cog_name}{Fore.RESET}")
                    log_success(f"Terminal hot-reload executed for {cog_name}")
                except Exception as e:
                    print(f"{LAVA_RED}[CLI] Failed to reload {cog_name}: {e}{Fore.RESET}")
                    
            elif action == "help":
                print(f"""
{CYAN}╔═══════════════════════════════════════════════════════════════════════╗
║                       LUKE.EXE TERMINAL CLI HELP                      ║
╠═══════════════════════════════════════════════════════════════════════╣
║  shutdown        — Safely shuts down the bot mainframe                ║
║  broadcast [msg] — Sends an announcement to all active servers        ║
║  reload [cog]    — Hot-reloads a specific extension module            ║
║  help            — Displays this command directory                    ║
╚═══════════════════════════════════════════════════════════════════════╝{Fore.RESET}
""")
            else:
                print(f"{YELLOW}[CLI] Unknown command '{action}'. Type 'help' for valid inputs.{Fore.RESET}")
                
        except Exception as e:
            log_error(f"Terminal CLI Error: {e}")

@bot.tree.error
async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.MissingPermissions):
        msg = "🔒 You don't have permission to use that."
    elif isinstance(error, app_commands.BotMissingPermissions):
        msg = f"⚠️ I'm missing permissions: {', '.join(error.missing_permissions)}"
    elif isinstance(error, app_commands.CommandOnCooldown):
        msg = f"⏳ Slow down! Try again in {error.retry_after:.0f}s."
    elif isinstance(error, app_commands.CheckFailure):
        msg = "🔒 You can't use that here."
    else:
        original = getattr(error, "original", error)
        cmd = interaction.command.qualified_name if interaction.command else "?"
        import traceback
        log_error(f"/{cmd} crashed: {original!r}\n" + "".join(traceback.format_exception(original)))
        msg = "💥 Something went wrong running that command. It's been logged."
    try:
        if interaction.response.is_done():
            await interaction.followup.send(msg, ephemeral=True)
        else:
            await interaction.response.send_message(msg, ephemeral=True)
    except discord.HTTPException:
        pass

@bot.event
async def on_error(event_method, *args, **kwargs):
    import traceback
    err_msg = traceback.format_exc()
    log_error(f"Unhandled Exception in {event_method}:\n{err_msg}")

_BOOTED = False

@bot.event
async def on_ready():
    global _BOOTED
    if _BOOTED:
        log_net("Gateway reconnected; skipping boot sequence.")
        return
    _BOOTED = True
    await cinematic_boot_sequence()
    
    print(ASCII_BANNER)
    print(f"{CYAN}═════════════════════════════════════════════════════════════════════════{Fore.RESET}")
    log_success(f"QUANTUM MAINFRAME LINK ESTABLISHED as {bot.user} (ID: {bot.user.id})")
    
    print(f"{CYAN}📂 ACTIVE NODES / SECTORS ({len(bot.guilds)}):{Fore.RESET}")
    for guild in bot.guilds:
        print(f"    └── \033[38;5;220m{guild.name}{Fore.RESET} [ID: {guild.id}] | Units: {guild.member_count}")

    print(f"{CYAN}═════════════════════════════════════════════════════════════════════════{Fore.RESET}")
    
    # 1. Register persistent views for Reaction Role panels across bot restarts
    if RRConfigView and os.path.exists(RR_DATA_FILE):
        try:
            with open(RR_DATA_FILE, "r") as f:
                rr_data = json.load(f)
            restored_count = 0
            for msg_id in rr_data.keys():
                bot.add_view(RRConfigView(int(msg_id)))
                restored_count += 1
            log_success(f"Restored {restored_count} reaction role persistent config view listeners.")
        except Exception as e:
            log_error(f"Failed to restore persistent reaction role views: {e}")

    # 1.5 PURGE LINGERING GUILD-SPECIFIC COMMAND DUPLICATES FROM DISCORD'S BACKEND
    try:
        for guild in bot.guilds:
            bot.tree.clear_commands(guild=guild)
            await bot.tree.sync(guild=guild)
        log_success("Purged stale guild-scoped command duplicates.")
    except Exception as e:
        log_error(f"Failed to clear old guild commands: {e}")

    # 2. Command Sync (Global Only - Prevents Command Duplication)
    try:
        synced = await bot.tree.sync()
        log_success(f"Synchronized {len(synced)} command vectors globally across the quantum grid.")

        by_cog = {}
        for cmd in bot.tree.get_commands():
            probe = cmd
            while isinstance(probe, app_commands.Group) and probe.commands:
                probe = probe.commands[0]
            binding = getattr(probe, "binding", None)
            owner = binding.__class__.__name__ if binding else "Core"
            by_cog.setdefault(owner, []).append(cmd)
        for owner in sorted(by_cog):
            print(f"\n{CYAN}╔═ [ {owner.upper()} ]{Fore.RESET}")
            for cmd in sorted(by_cog[owner], key=lambda c: c.name):
                if isinstance(cmd, app_commands.Group):
                    subs = ", ".join(c.name for c in cmd.commands)
                    print(f"    {CYAN}╠══{Fore.RESET} \033[38;5;45m/{cmd.name} \033[38;5;121m— {subs}{Fore.RESET}")
                else:
                    print(f"    {CYAN}╠══{Fore.RESET} \033[38;5;45m/{cmd.name} \033[38;5;121m— {cmd.description}{Fore.RESET}")

    except Exception as e:
        log_error(f"Command tree synchronization failed: {e}")
    
    print(f"{CYAN}═════════════════════════════════════════════════════════════════════════{Fore.RESET}")
    await asyncio.sleep(1)
    
    if not live_telemetry_loop.is_running():
        live_telemetry_loop.start()

    if not status_rotation_loop.is_running():
        status_rotation_loop.start()
        
    asyncio.create_task(terminal_command_listener())

@bot.event
async def on_guild_join(guild):
    log_success(f"Connected to new sector: {guild.name} ({guild.id}) — Global commands will propagate automatically.")

@bot.event
async def on_interaction(interaction: discord.Interaction):
    if interaction.type == discord.InteractionType.application_command:
        cmd_name = interaction.command.qualified_name if interaction.command else "unknown_command"
        guild_name = interaction.guild.name if interaction.guild else "Direct Link (DM)"
        log_command(interaction.user, cmd_name, guild_name)

async def load_extensions():
    cog_groups = {
        "CORE INFRASTRUCTURE & AUTOMATION": ["cogs.Profile", "cogs.Moderation", "cogs.WelcomeGoodbye", "cogs.Sniper", "cogs.Spawns", "cogs.Ticket", "cogs.Reminder"],
        "ECONOMY, BANKING & SHOPS": ["cogs.EconomySystem", "cogs.Daily", "cogs.CryptoMarket"],
        "MINI-GAMES, CASINO & GAMBLING": ["cogs.Blackjack", "cogs.Crime", "cogs.Games", "cogs.Sportsbet", "cogs.Giveaway", "cogs.Poll", "cogs.Quests", "cogs.Achievements", "cogs.Bounties"],
        "SOCIAL & VOICE MODULES": ["cogs.Vc", "cogs.VcLvl", "cogs.Menu", "cogs.Reputation", "cogs.Daddy", "cogs.Afk", "cogs.PetShop"],
        "ADVANCED TERMINAL & AI SYSTEMS": ["cogs.Info", "cogs.Hack", "cogs.Ai", "cogs.Weather", "cogs.News", "cogs.Translate", "cogs.Activities", "cogs.Automod", "cogs.ReactionRoles", "cogs.Hub"]
    }
    
    all_cogs = [cog for cogs in cog_groups.values() for cog in cogs]
    total_cogs = len(all_cogs)
    current_index = 0

    print(f"""{CYAN}{Style.BRIGHT}
    ╔═══════════════════════════════════════════════════════════════════════╗
    ║  [{GREEN}MAINFRAME{CYAN}]  {YELLOW}INITIALIZING SUBSYSTEM MODULES & NEURAL COGS       ║
    ╠═══════════════════════════════════════════════════════════════════════╣""")

    for section, cogs in cog_groups.items():
        print(f"    ║  {MAGENTA}► SECTION: {section.ljust(51)}{CYAN}║")
        for cog in cogs:
            current_index += 1
            progress_str = f"[{current_index}/{total_cogs}]"
            try:
                await bot.load_extension(cog)
                status_text = f"{GREEN}SUCCESS{CYAN}"
            except Exception as e:
                status_text = f"{LAVA_RED}FAILURE{CYAN}"
                log_error(f"Failed module {cog}: {e}")
            
            cog_line = f" {progress_str} {cog} -> {status_text}"
            print(f"    ║    {cog_line.ljust(63)}║")

    print(f"    ╚═══════════════════════════════════════════════════════════════════════╝{Fore.RESET}")

async def main():
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        log_error("CRITICAL: DISCORD_TOKEN matrix key is missing from your .env file!")
        return

    async with bot:
        await load_extensions()
        await bot.start(token, reconnect=True)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        final_servers = len(bot.guilds) if bot.guilds else 0
        final_users = sum(g.member_count for g in bot.guilds) if bot.guilds else 0
        total_uptime = int(time.time() - START_TIME)
        h, rem = divmod(total_uptime, 3600)
        m, s = divmod(rem, 60)
        final_uptime_str = f"{h}h {m}m {s}s"
        
        print(f"""
{LAVA_RED}{Style.BRIGHT}
  ██      ██    ██ ██    ██ ███████        ███████ ██    ██ ███████ 
  ██      ██    ██ ██   ██   ██            ██    ██   ██  ██      
  ██      ██    ██ █████     █████         █████   ███     █████   
  ██      ██    ██ ██  ██    ██            ██    ██   ██  ██      
  ███████  ██████  ██    ██ ███████        ███████ ██    ██ ███████ 
 
  ╔═══════════════════════════════════════════════════════════════════════╗
  ║  [{LAVA_RED}STATUS: OFFLINE{LAVA_RED}]  {LAVA_RED}MAINFRAME EMERGENCY SHUTDOWN         ║
  ║  ╠═══════════════════════════════════════════════════════════════════╣
  ║  {LAVA_RED}[TELEMETRY]{WHITE} Final Sectors Dropped: {str(final_servers).ljust(29)}{LAVA_RED}║
  ║  {LAVA_RED}[TELEMETRY]{WHITE} Final Network Units:   {str(final_users).ljust(29)}{LAVA_RED}║
  ║  {LAVA_RED}[TELEMETRY]{WHITE} Total Session Uptime:  {final_uptime_str.ljust(29)}{LAVA_RED}║
  ║  {LAVA_RED}[TELEMETRY]{WHITE} Commands Processed:    {str(TOTAL_COMMANDS_RUN).ljust(29)}{LAVA_RED}║
  ║  {LAVA_RED}[TELEMETRY]{WHITE} Packet Stream Count:   {str(PACKET_COUNTER).ljust(29)}{LAVA_RED}║
  ║  {LAVA_RED}[SECURITY OVERRIDE]{WHITE} Force-killed manually by Daddy Luke 💎   ║
  ╚═══════════════════════════════════════════════════════════════════════╝
{Fore.RESET}""")