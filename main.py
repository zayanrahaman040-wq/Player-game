import discord
from discord.ext import commands
import aiohttp
import os

TOKEN = os.getenv("DISCORD_TOKEN")
PLACE_ID = 7711635737
UNIVERSE_ID = 2992873140

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

# Chi ha fatto JOIN con quel codice
join_list = {}  # codice -> set di utenti discord

class JoinView(discord.ui.View):
    def __init__(self, proprietario, codice):
        super().__init__(timeout=None)
        self.proprietario = proprietario
        self.codice = codice
        # Bottone JOIN - apre Roblox
        join_btn = discord.ui.Button(label="🎮 JOIN - ENTRA NEL PRIVATO", style=discord.ButtonStyle.url, url=f"https://www.roblox.com/share?v=v2&code={codice}")
        self.add_item(join_btn)

    @discord.ui.button(label="👥 VEDI MEMBRI", style=discord.ButtonStyle.green)
    async def vedi(self, interaction: discord.Interaction, button: discord.ui.Button):
        membri = join_list.get(self.codice, set())
        # Totale EH V3 in tempo reale
        async with aiohttp.ClientSession() as session:
            async with session.get(f"https://games.roblox.com/v1/games?universeIds={UNIVERSE_ID}") as r:
                data = await r.json()
                total = data["data"][0]["playing"] if data.get("data") else 0
        
        embed = discord.Embed(title="🚨 MEMBRI NEL SERVER PRIVATO", color=0x00FF00)
        embed.add_field(name="👑 Proprietario", value=self.proprietario, inline=False)
        embed.add_field(name="🔑 Codice 8 caratteri", value=f"`{self.codice}`", inline=False)
        embed.add_field(name="👥 MEMBRI DENTRO ORA", value=f"**{len(membri)}** hanno fatto JOIN", inline=False)
        if membri:
            lista = "\n".join([f"• {m}" for m in list(membri)[:20]])
            embed.add_field(name="Chi c'è dentro:", value=lista, inline=False)
        else:
            embed.add_field(name="Chi c'è dentro:", value="Nessuno ha ancora premuto JOIN", inline=False)
        embed.add_field(name="🌍 Totale Emergency Hamburg V3", value=f"{total} online", inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="✅ SONO DENTRO!", style=discord.ButtonStyle.blurple)
    async def sono_dentro(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.codice not in join_list:
            join_list[self.codice] = set()
        join_list[self.codice].add(interaction.user.display_name)
        await interaction.response.send_message(f"✅ {interaction.user.display_name} sei dentro al privato `{self.codice}`!\nOra tutti vedono che ci sei con VEDI MEMBRI!", ephemeral=True)

@bot.event
async def on_ready():
    print(f"Bot online: {bot.user}")
    try:
        await bot.tree.sync()
    except Exception as e:
        print(e)

@bot.tree.command(name="cerca", description="Cerca privato: nome proprietario + codice 8 caratteri")
async def cerca(interaction: discord.Interaction, proprietario: str, codice: str):
    # Controlla che sia 8 caratteri
    codice = codice.strip().lower()
    if len(codice) != 8:
        await interaction.response.send_message(f"⚠️ Il codice deve essere di **8 caratteri**!\nTu hai messo `{codice}` = {len(codice)} caratteri.\nEsempio giusto: `s78hbp19`", ephemeral=True)
        return

    embed = discord.Embed(title="✅ SERVER PRIVATO TROVATO!", color=0x0099FF)
    embed.add_field(name="👑 Proprietario", value=proprietario, inline=False)
    embed.add_field(name="🔑 Codice 8 caratteri", value=f"`{codice}`", inline=False)
    embed.add_field(name="📱 Come entrare in gioco", value="1. Apri Emergency Hamburg V3\n2. Telefono in gioco\n3. Server Privati\n4. Metti codice `"+codice+"`\n5. Fai JOIN", inline=False)
    embed.add_field(name="👇 ORA:", value="1. Premi **JOIN** per entrare\n2. Premi **SONO DENTRO!** quando sei dentro\n3. Premi **VEDI MEMBRI** per vedere chi c'è!", inline=False)

    view = JoinView(proprietario, codice)
    await interaction.response.send_message(embed=embed, view=view)

bot.run(TOKEN)
