import discord
from discord import app_commands
from discord.ui import View, Button
import json
from datetime import datetime
import asyncio

# ---------------- CONFIG ----------------
TOKEN = "MTQ3MzE1NDg1NTU2Nzg4NDMzOQ.GGQGTQ.gSckPXrETAgzWfpXXJ-JH9XlqexDfxJQGTBFgE"

REQUIRED_ROLE_NAME = "Junior Moderator"
CLOCKED_ROLE_NAME = "Clocked-In"

ADMIN_IDS = [
    743203080773828670,
    823552875766349825,
    1303496457319350314,
    1467325360113717394
]

TICKET_CATEGORY_IDS = [
    1467618165478396025,
    1460052430585598023,
    1460061380563566764,
    1460061342462378024,
    1459799510720053268,
    145790140543507222,
    1458946830191689800
]

DATA_FILE = "clock_data.json"
INACTIVITY_LIMIT = 50 * 60  # 50 minutes in seconds
# ----------------------------------------

intents = discord.Intents.default()
intents.members = True
intents.messages = True
intents.message_content = True

client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)

# ---------------- DATA ----------------
def load_data():
    try:
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    except:
        return {}

def save_data():
    with open(DATA_FILE, "w") as f:
        json.dump(clock_data, f, indent=4)

clock_data = load_data()

def ensure_user(guild_id, user_id):
    if guild_id not in clock_data:
        clock_data[guild_id] = {}
    if user_id not in clock_data[guild_id]:
        clock_data[guild_id][user_id] = {
            "total_seconds": 0,
            "brownie_points": 0,
            "progress_counter": 0,
            "messages": 0,
            "tickets": 0,
            "active": False,
            "start_time": None,
            "last_active": None,
            "log": []
        }
    return clock_data[guild_id][user_id]

def format_time(seconds):
    h, r = divmod(int(seconds), 3600)
    m, _ = divmod(r, 60)
    return f"{h}:{m:02}"

# ---------------- EXTREME SCALING ----------------
def messages_required(bp):
    """Scaling: more BP requires more messages"""
    if bp < 20:
        return 5
    elif bp < 40:
        return 10
    elif bp < 60:
        return 20
    elif bp < 75:
        return 35
    elif bp < 85:
        return 55
    elif bp < 93:
        return 80
    elif bp < 98:
        return 110
    else:
        return 150

# ---------------- CLOCK VIEW ----------------
class MultiClockView(View):
    def __init__(self, guild):
        super().__init__(timeout=None)
        self.guild = guild

    @discord.ui.button(label="Clock In", style=discord.ButtonStyle.success)
    async def clock_in(self, interaction: discord.Interaction, button: Button):

        if REQUIRED_ROLE_NAME not in [r.name for r in interaction.user.roles]:
            await interaction.response.send_message("❌ You don't have permission.", ephemeral=True)
            return

        data = ensure_user(str(self.guild.id), str(interaction.user.id))

        if data["active"]:
            await interaction.response.send_message("❌ Already clocked in.", ephemeral=True)
            return

        data["active"] = True
        data["start_time"] = datetime.utcnow().timestamp()
        data["last_active"] = datetime.utcnow().timestamp()
        save_data()

        role = discord.utils.get(self.guild.roles, name=CLOCKED_ROLE_NAME)
        if role:
            await interaction.user.add_roles(role)

        await interaction.response.send_message("🟢 Clocked in! Stay active to earn Brownie Points.", ephemeral=True)

    @discord.ui.button(label="Clock Out", style=discord.ButtonStyle.danger)
    async def clock_out(self, interaction: discord.Interaction, button: Button):

        data = ensure_user(str(self.guild.id), str(interaction.user.id))

        if not data["active"]:
            await interaction.response.send_message("❌ Not clocked in.", ephemeral=True)
            return

        now = datetime.utcnow().timestamp()
        worked = int(now - data.get("start_time", now))
        data["total_seconds"] += worked
        data["active"] = False
        data["start_time"] = None
        data["progress_counter"] = 0

        # 1 BP per full hour worked
        hours = worked // 3600
        if hours > 0:
            data["brownie_points"] = min(100, data["brownie_points"] + hours)

        save_data()

        role = discord.utils.get(self.guild.roles, name=CLOCKED_ROLE_NAME)
        if role:
            await interaction.user.remove_roles(role)

        await interaction.response.send_message(
            f"🔴 Clocked out! Shift: {format_time(worked)}. You earned {hours} BP.", ephemeral=True
        )

# ---------------- COMMANDS ----------------
@tree.command(name="clocklist", description="Show the clock panel")
async def clocklist(interaction: discord.Interaction):
    embed = discord.Embed(
        title="⏱ Clock Panel",
        description="Clock in before working tickets.",
        color=discord.Color.blue()
    )
    await interaction.response.send_message(embed=embed, view=MultiClockView(interaction.guild))

@tree.command(name="stat", description="View your stats")
async def stat(interaction: discord.Interaction):
    data = ensure_user(str(interaction.guild.id), str(interaction.user.id))
    required = messages_required(data.get("brownie_points", 0))
    progress = data.get("progress_counter", 0)

    embed = discord.Embed(title=f"📊 {interaction.user.display_name} Stats", color=discord.Color.purple())
    embed.add_field(name="Brownie Points", value=f"{data['brownie_points']} / 100", inline=False)
    embed.add_field(name="Progress to Next BP", value=f"{progress} / {required}", inline=False)
    embed.add_field(name="Tickets", value=str(data["tickets"]), inline=True)
    embed.add_field(name="Messages", value=str(data["messages"]), inline=True)
    embed.add_field(name="Hours Worked", value=format_time(data["total_seconds"]), inline=False)
    await interaction.response.send_message(embed=embed)

@tree.command(name="leaderboard", description="Top Brownie Points")
async def leaderboard(interaction: discord.Interaction):
    guild_data = clock_data.get(str(interaction.guild.id), {})
    sorted_users = sorted(guild_data.items(), key=lambda x: x[1]["brownie_points"], reverse=True)[:10]
    desc = ""
    for i, (uid, data) in enumerate(sorted_users, 1):
        member = interaction.guild.get_member(int(uid))
        if member:
            desc += f"#{i} — {member.display_name}: {data['brownie_points']} BP\n"
    embed = discord.Embed(title="🍪 Leaderboard", description=desc or "No data.", color=discord.Color.green())
    await interaction.response.send_message(embed=embed)

@tree.command(name="addbp", description="Add BP to a member (Admin only)")
@app_commands.describe(member="Target member", amount="Amount of BP to add")
async def addbp(interaction: discord.Interaction, member: discord.Member, amount: int):
    if interaction.user.id not in ADMIN_IDS:
        await interaction.response.send_message("❌ No permission.", ephemeral=True)
        return
    data = ensure_user(str(interaction.guild.id), str(member.id))
    data["brownie_points"] = min(100, data["brownie_points"] + amount)
    save_data()
    await interaction.response.send_message(f"✅ Added {amount} BP to {member.mention}", ephemeral=True)

@tree.command(name="removebp", description="Remove BP from a member (Admin only)")
@app_commands.describe(member="Target member", amount="Amount of BP to remove")
async def removebp(interaction: discord.Interaction, member: discord.Member, amount: int):
    if interaction.user.id not in ADMIN_IDS:
        await interaction.response.send_message("❌ No permission.", ephemeral=True)
        return
    data = ensure_user(str(interaction.guild.id), str(member.id))
    data["brownie_points"] = max(0, data["brownie_points"] - amount)
    save_data()
    await interaction.response.send_message(f"✅ Removed {amount} BP from {member.mention}", ephemeral=True)

@tree.command(name="resetbp", description="Reset BP for all users (Admin only)")
async def resetbp(interaction: discord.Interaction):
    if interaction.user.id not in ADMIN_IDS:
        await interaction.response.send_message("❌ No permission.", ephemeral=True)
        return
    guild_id = str(interaction.guild.id)
    if guild_id in clock_data:
        for user in clock_data[guild_id]:
            clock_data[guild_id][user]["brownie_points"] = 0
            clock_data[guild_id][user]["progress_counter"] = 0
    save_data()
    await interaction.response.send_message("✅ All BP reset.", ephemeral=True)

# ---------------- MESSAGE EVENT ----------------
@client.event
async def on_message(message):
    if message.author.bot or not message.guild:
        return

    guild = message.guild
    role = discord.utils.get(guild.roles, name=CLOCKED_ROLE_NAME)
    if not role or role not in message.author.roles:
        return
    if message.channel.category_id not in TICKET_CATEGORY_IDS:
        return

    data = ensure_user(str(guild.id), str(message.author.id))

    # Update activity
    data["last_active"] = datetime.utcnow().timestamp()
    data["messages"] += 1
    data["tickets"] += 1
    data["progress_counter"] = data.get("progress_counter", 0) + 1

    # Check for BP scaling
    required = messages_required(data["brownie_points"])
    if data["progress_counter"] >= required and data["brownie_points"] < 100:
        data["brownie_points"] += 1
        data["progress_counter"] = 0
        await message.channel.send(f"🍪 {message.author.mention} earned 1 Brownie Point!", delete_after=5)

    save_data()

# ---------------- INACTIVITY CHECK ----------------
async def inactivity_check():
    await client.wait_until_ready()
    while not client.is_closed():
        now_ts = datetime.utcnow().timestamp()
        for guild_id, users in clock_data.items():
            guild = client.get_guild(int(guild_id))
            if not guild:
                continue
            role = discord.utils.get(guild.roles, name=CLOCKED_ROLE_NAME)
            for uid, data in users.items():
                if data["active"]:
                    last_active = data.get("last_active") or data.get("start_time") or now_ts
                    if now_ts - last_active > INACTIVITY_LIMIT:
                        # Clock out
                        data["active"] = False
                        worked = int(now_ts - data.get("start_time", now_ts))
                        data["total_seconds"] += worked
                        hours = worked // 3600
                        if hours > 0:
                            data["brownie_points"] = min(100, data["brownie_points"] + hours)
                        data["start_time"] = None
                        data["progress_counter"] = 0

                        member = guild.get_member(int(uid))
                        if member and role and role in member.roles:
                            await member.remove_roles(role)
                            try:
                                await member.send(f"⏰ You were clocked out due to 50 minutes of inactivity.")
                            except:
                                pass
        save_data()
        await asyncio.sleep(60)

# ---------------- READY ----------------
@client.event
async def on_ready():
    await tree.sync()
    print(f"✅ Logged in as {client.user}")
    client.loop.create_task(inactivity_check())

# ---------------- RUN ----------------
client.run(TOKEN)
