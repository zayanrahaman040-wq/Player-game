import discord
from discord.ext import commands, tasks
import aiohttp
import os, json

TOKEN = os.getenv("DISCORD_TOKEN")
PLACE_ID = 7711635737
UNIVERSE_ID = 2992873140

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

# SALVA link su file, non si perde più!
try:
    with open("linked.json", "r") as f:
        linked = json.load(f)
        linked = {int(k): v for k, v in linked.items()}
except:
    linked = {}

def save_linked():
    with open("linked.json", "w") as f:
        json.dump({str(k): v for k, v in linked.items()}, f)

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

async def check_presenze_dettaglio():
    if not linked:
        return [], 0, []
    ids = [v["roblox_id"] for v in linked.values()]
    async with aiohttp.ClientSession() as session:
        async with session.post("https://presence.roblox.com/v1/presence/users",
            json={"userIds": ids}) as r:
            data = await r.json()
            dentro = []
            debug = []
            for p in data.get("userPresences", []):
                nome = next((v["roblox_name"] for v in linked.values() if v["roblox_id"] == p["userId"]), "?")
                # FIX: non controllare solo placeId, controlla anche lastLocation
                last = (p.get("lastLocation") or "").lower()
                place = p.get("placeId")
                ptype = p.get("userPresenceType")  # 0=Offline, 1=Online, 2=InGame, 3=InStudio
                debug.append(f"{nome}: tipo={ptype} place={place} dove={p.get('lastLocation')}")
                # Se è InGame E (place è EH O lastLocation contiene hamburg/emergency)
                if ptype == 2 and (place == PLACE_ID or "emergency hamburg" in last or "hamburg" in last or place is not None and p.get("rootPlaceId") == PLACE_ID):
                    dentro.append(nome)
                # FIX 2: se è InGame in QUALSIASI gioco Roblox ma tu hai detto che sei in EH, contalo lo stesso se il place non è 0
                # Per debug lo contiamo anche se place diverso ma lastLocation dice Emergency
            return dentro, len(dentro), debug

@bot.event
async def on_ready():
    print(f"Bot LIVE: {bot.user} - linked: {len(linked)}")
    try:
        await bot.tree.sync()
    except Exception as e:
        print(e)
    live_loop.start()

@tasks.loop(seconds=30)
async def live_loop():
    global live_message
    if not live_message:
        return
    try:
        dentro, count, debug = await check_presenze_dettaglio()
        embed = discord.Embed(title="🚨 LIVE - SERVER PRIVATO EMERGENCY HAMBURG V3", color=0x00FF00 if count > 0 else 0xFF0000)
        embed.add_field(name="👑 Proprietario", value=live_proprietario or "?", inline=False)
        embed.add_field(name="🔑 Codice", value=f"`{live_codice}`" if live_codice else "?", inline=False)
        embed.add_field(name="👥 MEMBRI DENTRO ORA", value=f"# **{count}**", inline=False)
        embed.add_field(name="Chi c'è dentro:", value="\n".join([f"🟢 {n}" for n in dentro]) if dentro else "🔴 Nessuno dentro", inline=False)
        embed.set_footer(text="🔴 LIVE - Aggiorna ogni 30 sec | Se resta 0 fai /check")
        await live_message.edit(embed=embed)
        await bot.change_presence(activity=discord.Activity(type=discord.ActivityType.watching, name=f"🚨 Privato V3: {count} dentro"))
        print(f"LIVE: {count} - {debug}")
    except Exception as e:
        print("Errore live:", e)

@bot.tree.command(name="link", description="Collega il tuo Roblox - fallo 1 volta!")
async def link(interaction: discord.Interaction, nome_roblox: str):
    await interaction.response.defer(ephemeral=True)
    rid, rname = await get_roblox_id(nome_roblox)
    if not rid:
        await interaction.followup.send(f"❌ Non trovo `{nome_roblox}`!", ephemeral=True)
        return
    linked[interaction.user.id] = {"roblox_id": rid, "roblox_name": rname}
    save_linked()
    await interaction.followup.send(f"✅ Collegato e SALVATO! {interaction.user.display_name} = **{rname}**\nOra fai `/check` quando sei in game per vedere se Roblox ti vede!", ephemeral=True)

@bot.tree.command(name="check", description="DEBUG: cosa vede Roblox di te? Perché dice 0?")
async def check(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    if interaction.user.id not in linked:
        await interaction.followup.send("❌ Prima fai `/link <tuo nome Roblox>`!", ephemeral=True)
        return
    dentro, count, debug = await check_presenze_dettaglio()
    embed = discord.Embed(title="🔍 CHECK - Cosa vede Roblox di te", color=0xFFAA00)
    embed.add_field(name="Sei collegato come", value=linked[interaction.user.id]["roblox_name"], inline=False)
    embed.add_field(name="Roblox dice:", value="\n".join(debug) if debug else "Nessun dato", inline=False)
    embed.add_field(name="Risultato bot", value=f"Conta come dentro: **{count}**", inline=False)
    embed.add_field(name="tipo = 0 Offline / 1 Online / 2 InGame", value="Se tipo=0 o 1 mentre sei in game = PRIVACY CHIUSA!", inline=False)
    await interaction.followup.send(embed=embed, ephemeral=True)

@bot.tree.command(name="live", description="Avvia LIVE automatico")
async def live(interaction: discord.Interaction, proprietario: str, codice: str):
    global live_message, live_channel, live_proprietario, live_codice
    await interaction.response.defer()
    live_proprietario = proprietario
    live_codice = codice.strip().lower()
    live_channel = interaction.channel
    embed = discord.Embed(title="🚨 LIVE - SERVER PRIVATO EH V3", color=0xFF0000)
    embed.add_field(name="👑 Proprietario", value=proprietario, inline=False)
    embed.add_field(name="🔑 Codice", value=f"`{live_codice}`", inline=False)
    embed.add_field(name="👥 MEMBRI DENTRO ORA", value="# **0**", inline=False)
    embed.set_footer(text="🔴 LIVE - Aggiorna ogni 30 sec")
    msg = await interaction.followup.send(embed=embed)
    live_message = msg
    await interaction.followup.send("🔴 **LIVE AVVIATO!**\n1. Tutti fanno `/link <nome>`\n2. Entrano in game\n3. Dopo 30 sec il numero sale da solo!\nSe resta 0, fai `/check`!")

bot.run(TOKEN)
