import discord
from discord.ext import commands
import aiohttp
import os

TOKEN = os.getenv("DISCORD_TOKEN")
PLACE_ID = 7711635737  # Emergency Hamburg V3
UNIVERSE_ID = 2992873140

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

# Salva i server trovati per ogni utente Discord
server_cache = {}

async def get_user_id(username):
    async with aiohttp.ClientSession() as session:
        async with session.post("https://users.roblox.com/v1/usernames/users",
            json={"usernames": [username], "excludeBannedUsers": True}) as r:
            data = await r.json()
            if data.get("data"):
                return data["data"][0]["id"], data["data"][0]["name"], data["data"][0]["displayName"]
    return None, None, None

async def get_private_servers(place_id, owner_id=None):
    # Endpoint che usa Roblox per listare i server privati
    urls = []
    if owner_id:
        urls.append(f"https://www.roblox.com/games/get-private-servers?placeId={place_id}&ownerId={owner_id}&page=1")
    urls.append(f"https://games.roblox.com/v1/games/{place_id}/servers/Private?limit=100&sortOrder=Desc")
    
    async with aiohttp.ClientSession() as session:
        for url in urls:
            try:
                async with session.get(url) as r:
                    if r.status != 200:
                        continue
                    data = await r.json()
                    # Formato 1: get-private-servers
                    if "privateServers" in data:
                        out = []
                        for s in data["privateServers"]:
                            out.append({
                                "id": str(s.get("id") or s.get("vipServerId") or s.get("serverId")),
                                "name": s.get("name") or "Server Privato",
                                "playing": s.get("playing") or s.get("playerCount") or 0,
                                "max": s.get("maxPlayers") or 30,
                                "owner": s.get("owner", {}).get("name") if isinstance(s.get("owner"), dict) else "",
                            })
                        if out:
                            return out
                    # Formato 2: games API
                    if "data" in data:
                        out = []
                        for s in data["data"]:
                            out.append({
                                "id": str(s["id"]),
                                "name": f"Server {s['id'][:8]}",
                                "playing": s.get("playing", 0),
                                "max": s.get("maxPlayers", 30),
                                "owner": "",
                            })
                        if out:
                            return out
            except Exception as e:
                print("Errore server list:", e)
                continue
    return []

async def get_server_players(server_id):
    # Prova a prendere i player del server
    async with aiohttp.ClientSession() as session:
        # Metodo: lista server pubblici/privati e cerca l'ID
        for server_type in ["Private", "Public"]:
            try:
                async with session.get(f"https://games.roblox.com/v1/games/{PLACE_ID}/servers/{server_type}?limit=100") as r:
                    if r.status != 200:
                        continue
                    data = await r.json()
                    for s in data.get("data", []):
                        if str(s["id"]) == str(server_id):
                            return s.get("playing", 0), s.get("maxPlayers", 30), s.get("playerTokens", [])
            except:
                continue
    return None, None, []

class ServerButton(discord.ui.Button):
    def __init__(self, server, owner_name):
        super().__init__(label=f"{server['name']} - {server['playing']}/{server['max']} 🟢", style=discord.ButtonStyle.green, custom_id=f"srv_{server['id'][:20]}")
        self.server = server
        self.owner_name = owner_name

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        playing, maxp, _ = await get_server_players(self.server["id"])
        if playing is None:
            playing = self.server["playing"]
            maxp = self.server["max"]
        
        embed = discord.Embed(title=f"🚨 MEMBRI NEL SERVER PRIVATO", color=0x00FF00)
        embed.add_field(name="👑 Proprietario", value=self.owner_name, inline=False)
        embed.add_field(name="🖥️ Server", value=self.server["name"], inline=False)
        embed.add_field(name="👥 MEMBRI DENTRO ORA", value=f"**{playing} / {maxp}**", inline=False)
        if playing == 0:
            embed.add_field(name="Stato", value="🔴 VUOTO - Nessuno dentro", inline=False)
        elif playing >= maxp:
            embed.add_field(name="Stato", value="🟡 PIENO", inline=False)
        else:
            embed.add_field(name="Stato", value=f"🟢 APERTO - {maxp - playing} posti liberi!", inline=False)
        embed.set_footer(text="Premi di nuovo il bottone per aggiornare")
        await interaction.followup.send(embed=embed)

class ServerView(discord.ui.View):
    def __init__(self, servers, owner_name):
        super().__init__(timeout=180)
        for s in servers[:5]:  # max 5 bottoni
            self.add_item(ServerButton(s, owner_name))

@bot.event
async def on_ready():
    print(f"Bot online: {bot.user}")
    try:
        synced = await bot.tree.sync()
        print(f"Sync {len(synced)}")
    except Exception as e:
        print(e)

@bot.tree.command(name="cerca", description="Cerca i server privati di un proprietario - scrivi il nome Roblox")
async def cerca(interaction: discord.Interaction, proprietario: str):
    await interaction.response.defer()
    
    # 1. Trova ID dal nome
    user_id, username, display = await get_user_id(proprietario)
    if not user_id:
        await interaction.followup.send(f"❌ Non trovo il giocatore Roblox `{proprietario}`\nControlla il nome e riprova!")
        return
    
    # 2. CERCA server
    await interaction.followup.send(f"🔍 Sto cercando i server privati di **{display}** (@{username})...")
    servers = await get_private_servers(PLACE_ID, owner_id=user_id)
    
    if not servers:
        await interaction.followup.send(
            f"❌ Non trovo server privati per **{username}**\n\n"
            f"Motivi:\n"
            f"• Il server è V3 in-game (telefono) e non Roblox VIP - allora Roblox non lo mostra\n"
            f"• Il proprietario ha i server privati nascosti\n"
            f"• Scrivi il nome esatto, senza @"
        )
        return
    
    embed = discord.Embed(title=f"🔍 Server privati di {display} (@{username})", color=0x0099FF)
    embed.add_field(name="Trovati", value=f"**{len(servers)}** server", inline=False)
    embed.add_field(name="👇 PREMI UN SERVER PER VEDERE I MEMBRI", value="Clicca il bottone verde del server che vuoi!", inline=False)
    
    view = ServerView(servers, username)
    await interaction.followup.send(embed=embed, view=view)

@bot.tree.command(name="online", description="Quanti sono in Emergency Hamburg V3 in totale?")
async def online(interaction: discord.Interaction):
    await interaction.response.defer()
    async with aiohttp.ClientSession() as session:
        async with session.get(f"https://games.roblox.com/v1/games?universeIds={UNIVERSE_ID}") as r:
            data = await r.json()
            total = data["data"][0]["playing"] if data.get("data") else 0
    await interaction.followup.send(f"🚨 **Emergency Hamburg V3: {total} online** in totale")

bot.run(TOKEN)
