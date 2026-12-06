import discord
from discord.ext import commands, tasks
import aiohttp
import os

TOKEN = os.getenv("DISCORD_TOKEN")
PLACE_ID = 7711635737  # Emergency Hamburg V3
UNIVERSE_ID = 2992873140

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

# Chi è collegato: discord_id -> {roblox_id, roblox_name}
linked = {}
# Messaggio LIVE
live_message = None
live_channel = None
live_proprietario = ""
live_codice = ""

async def get_roblox_id(username):
    async with aiohttp.ClientSession() as session:
        async with session.post("https://users.roblox.com/v1/usernames/users",
            json={"usernames": [username], "excludeBannedUsers": True}) as r:
            data = await r.json()
            if data.get("data"):
                return data["data"][0]["id"], data["data"][0]["name"]
    return None, None

async def check_presenze():
    # Controlla dove stanno giocando tutti i collegati
    if not linked:
        return [], 0
    ids = [v["roblox_id"] for v in linked.values()]
    async with aiohttp.ClientSession() as session:
        async with session.post("https://presence.roblox.com/v1/presence/users",
            json={"userIds": ids}) as r:
            data = await r.json()
            dentro = []
            for p in data.get("userPresences", []):
                # 2 = InGame
                if p.get("userPresenceType") == 2 and p.get("placeId") == PLACE_ID:
                    # Trova nome
                    for v in linked.values():
                        if v["roblox_id"] == p["userId"]:
                            dentro.append(v["roblox_name"])
                            break
            return dentro, len(dentro)

@bot.event
async def on_ready():
    print(f"Bot LIVE: {bot.user}")
    try:
        await bot.tree.sync()
    except Exception as e:
        print(e)
    live_loop.start()

@tasks.loop(seconds=30)
async def live_loop():
    global live_message
    if not live_message or not live_channel:
        return
    try:
        dentro, count = await check_presenze()
        embed = discord.Embed(title="🚨 LIVE - SERVER PRIVATO EMERGENCY HAMBURG V3", color=0x00FF00 if count > 0 else 0xFF0000)
        embed.add_field(name="👑 Proprietario", value=live_proprietario or "?", inline=False)
        embed.add_field(name="🔑 Codice", value=f"`{live_codice}`" if live_codice else "?", inline=False)
        embed.add_field(name="👥 MEMBRI DENTRO ORA", value=f"# **{count}**", inline=False)
        if dentro:
            embed.add_field(name="Chi c'è dentro:", value="\n".join([f"🟢 {n}" for n in dentro]), inline=False)
        else:
            embed.add_field(name="Chi c'è dentro:", value="🔴 Nessuno dentro - server vuoto", inline=False)
        embed.set_footer(text="🔴 LIVE - Si aggiorna da solo ogni 30 secondi | Fai /link per essere contato!")
        await live_message.edit(embed=embed)
        # Anche status bot
        await bot.change_presence(activity=discord.Activity(type=discord.ActivityType.watching, name=f"🚨 Privato V3: {count} dentro"))
        print(f"LIVE update: {count} dentro: {dentro}")
    except Exception as e:
        print("Errore live:", e)

@bot.tree.command(name="link", description="Collega il tuo Roblox per essere contato in LIVE - fallo 1 volta!")
async def link(interaction: discord.Interaction, nome_roblox: str):
    await interaction.response.defer(ephemeral=True)
    rid, rname = await get_roblox_id(nome_roblox)
    if not rid:
        await interaction.followup.send(f"❌ Non trovo `{nome_roblox}` su Roblox!", ephemeral=True)
        return
    linked[interaction.user.id] = {"roblox_id": rid, "roblox_name": rname}
    await interaction.followup.send(f"✅ Collegato! **{interaction.user.display_name}** = Roblox **{rname}**\nOra quando entri in Emergency Hamburg V3, il bot ti conta da solo in LIVE!", ephemeral=True)

@bot.tree.command(name="live", description="Avvia il LIVE automatico del privato - chi entra, numero sale da solo!")
async def live(interaction: discord.Interaction, proprietario: str, codice: str):
    global live_message, live_channel, live_proprietario, live_codice
    await interaction.response.defer()
    live_proprietario = proprietario
    live_codice = codice.strip().lower()
    live_channel = interaction.channel
    
    embed = discord.Embed(title="🚨 LIVE - SERVER PRIVATO EMERGENCY HAMBURG V3", color=0xFF0000)
    embed.add_field(name="👑 Proprietario", value=proprietario, inline=False)
    embed.add_field(name="🔑 Codice", value=f"`{live_codice}`", inline=False)
    embed.add_field(name="👥 MEMBRI DENTRO ORA", value="# **0**", inline=False)
    embed.add_field(name="Chi c'è dentro:", value="🔴 Nessuno dentro", inline=False)
    embed.set_footer(text="🔴 LIVE - Si aggiorna da solo ogni 30 secondi")
    
    msg = await interaction.followup.send(embed=embed)
    live_message = msg
    await interaction.followup.send(f"🔴 **LIVE AVVIATO!**\n\nTutti devono fare `/link <nome Roblox>` 1 volta.\nPoi quando entrano nel privato, il numero sale da solo:\n`0 -> 1 -> 2 -> 3` AUTOMATICO!")

@bot.tree.command(name="online", description="Quanti sono dentro ora?")
async def online(interaction: discord.Interaction):
    await interaction.response.defer()
    dentro, count = await check_presenze()
    embed = discord.Embed(title="🚨 MEMBRI ORA", color=0x00FF00)
    embed.add_field(name="👥 DENTRO ORA", value=f"**{count}**", inline=False)
    if dentro:
        embed.add_field(name="Chi:", value="\n".join(dentro), inline=False)
    await interaction.followup.send(embed=embed)

bot.run(TOKEN)
