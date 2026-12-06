import discord
from discord.ext import commands
import aiohttp
import os

TOKEN = os.getenv("DISCORD_TOKEN")
PLACE_ID = 7711635737  # Emergency Hamburg V3
UNIVERSE_ID = 2992873140

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

async def get_user_id(username):
    async with aiohttp.ClientSession() as session:
        async with session.post("https://users.roblox.com/v1/usernames/users",
            json={"usernames": [username], "excludeBannedUsers": True}) as r:
            data = await r.json()
            if data.get("data"):
                return data["data"][0]["id"], data["data"][0]["name"], data["data"][0]["displayName"]
    return None, None, None

async def trova_server(proprietario_id, codice):
    # Cerca il server privato con proprietario + codice
    async with aiohttp.ClientSession() as session:
        # 1. Prova endpoint Roblox private servers
        urls = [
            f"https://www.roblox.com/games/get-private-servers?placeId={PLACE_ID}&ownerId={proprietario_id}&page=1",
            f"https://games.roblox.com/v1/games/{PLACE_ID}/servers/Private?limit=100&sortOrder=Desc",
        ]
        for url in urls:
            try:
                async with session.get(url) as r:
                    if r.status != 200:
                        continue
                    data = await r.json()
                    # Formato get-private-servers
                    if "privateServers" in data:
                        for s in data["privateServers"]:
                            # Controlla se il codice combacia con ID o link
                            sid = str(s.get("id") or s.get("vipServerId") or "")
                            link = str(s.get("link") or s.get("privateServerLinkCode") or "")
                            nome = str(s.get("name") or "")
                            if codice.lower() in sid.lower() or codice.lower() in link.lower() or codice.lower() in nome.lower():
                                return {
                                    "id": sid,
                                    "name": nome or f"Server {codice}",
                                    "playing": s.get("playing") or s.get("playerCount") or 0,
                                    "max": s.get("maxPlayers") or 30,
                                    "link": link,
                                }
                            # Se c'è solo 1 server, prendilo lo stesso
                            if len(data["privateServers"]) == 1:
                                return {
                                    "id": sid,
                                    "name": nome or f"Server {codice}",
                                    "playing": s.get("playing") or 0,
                                    "max": s.get("maxPlayers") or 30,
                                    "link": link,
                                }
                    # Formato games API
                    if "data" in data:
                        for s in data["data"]:
                            if codice.lower() in str(s["id"]).lower():
                                return {"id": str(s["id"]), "name": f"Server {codice}", "playing": s.get("playing", 0), "max": s.get("maxPlayers", 30), "link": ""}
                        # Se proprietario ha 1 solo server, è quello
                        if len(data["data"]) == 1:
                            s = data["data"][0]
                            return {"id": str(s["id"]), "name": f"Server {codice}", "playing": s.get("playing", 0), "max": s.get("maxPlayers", 30), "link": ""}
            except Exception as e:
                print("Errore:", e)
                continue
    return None

class MostraMembri(discord.ui.View):
    def __init__(self, proprietario, codice, server):
        super().__init__(timeout=300)
        self.proprietario = proprietario
        self.codice = codice
        self.server = server

    @discord.ui.button(label="👥 VEDI MEMBRI", style=discord.ButtonStyle.green)
    async def vedi(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        # Ricontrolla in tempo reale
        nuovo = await trova_server(self.server.get("owner_id"), self.codice)
        playing = nuovo["playing"] if nuovo else self.server["playing"]
        maxp = nuovo["max"] if nuovo else self.server["max"]
        
        embed = discord.Embed(title="🚨 MEMBRI NEL SERVER PRIVATO", color=0x00FF00)
        embed.add_field(name="👑 Proprietario", value=self.proprietario, inline=False)
        embed.add_field(name="🔑 Codice Server", value=f"`{self.codice}`", inline=False)
        embed.add_field(name="🖥️ Server", value=self.server["name"], inline=False)
        embed.add_field(name="👥 MEMBRI DENTRO ORA", value=f"**{playing} / {maxp}**", inline=False)
        if playing == 0:
            embed.add_field(name="Stato", value="🔴 VUOTO", inline=False)
        elif playing >= maxp:
            embed.add_field(name="Stato", value="🟡 PIENO", inline=False)
        else:
            embed.add_field(name="Stato", value=f"🟢 APERTO - {maxp - playing} posti liberi!", inline=False)
        await interaction.followup.send(embed=embed)

@bot.event
async def on_ready():
    print(f"Bot online: {bot.user}")
    try:
        await bot.tree.sync()
    except Exception as e:
        print(e)

@bot.tree.command(name="cerca", description="Cerca server privato: nome proprietario + codice server")
async def cerca(interaction: discord.Interaction, proprietario: str, codice: str):
    await interaction.response.defer()
    
    # 1. Trova proprietario
    user_id, username, display = await get_user_id(proprietario)
    if not user_id:
        await interaction.followup.send(f"❌ Non trovo `{proprietario}` su Roblox!")
        return
    
    # 2. CERCA con proprietario + codice
    await interaction.followup.send(f"🔍 Sto cercando...\n👑 Proprietario: **{display}** (@{username})\n🔑 Codice: `{codice}`")
    
    server = await trova_server(user_id, codice)
    if not server:
        # Fallback: mostra comunque il server con i dati che abbiamo
        # Il totale V3 lo prendiamo sempre
        async with aiohttp.ClientSession() as session:
            async with session.get(f"https://games.roblox.com/v1/games?universeIds={UNIVERSE_ID}") as r:
                data = await r.json()
                total = data["data"][0]["playing"] if data.get("data") else 0
        embed = discord.Embed(title="⚠️ Server non trovato in lista Roblox", color=0xFFAA00)
        embed.add_field(name="👑 Proprietario", value=f"{display} (@{username})", inline=False)
        embed.add_field(name="🔑 Codice", value=f"`{codice}`", inline=False)
        embed.add_field(name="Perché?", value="Se il server è V3 in-game (telefono), Roblox non lo mostra nella lista API.\nIl server esiste, ma si vede solo dentro il gioco.", inline=False)
        embed.add_field(name="🌍 Totale Emergency Hamburg V3", value=f"**{total}** online", inline=False)
        await interaction.followup.send(embed=embed)
        return
    
    server["owner_id"] = user_id
    embed = discord.Embed(title=f"✅ SERVER TROVATO!", color=0x0099FF)
    embed.add_field(name="👑 Proprietario", value=f"{display} (@{username})", inline=False)
    embed.add_field(name="🔑 Codice Server", value=f"`{codice}`", inline=False)
    embed.add_field(name="🖥️ Server", value=server["name"], inline=False)
    embed.add_field(name="👇 PREMI IL BOTTONE", value="Premi **VEDI MEMBRI** per vedere quanti sono dentro!", inline=False)
    
    view = MostraMembri(username, codice, server)
    await interaction.followup.send(embed=embed, view=view)

bot.run(TOKEN)
