import discord
from discord.ext import commands, tasks
from discord import app_commands
import aiohttp
import asyncio
from datetime import datetime

# ============================================================
# CONFIGURATION — modifie ces valeurs
# ============================================================
TOKEN = "MTQ5NTUxNzM0NjU5MTQwODIzOQ.GT8mWH.3FgR-Wx8VJzkA3FBNGDb-4CNqqDQka9RtXWEIY
"
SALON_ALERTES_ID = 1495516502508699910       # Clic droit sur #alertes-deals → Copier l'ID
SALON_MARGE_ID =1495516705818935317        # Clic droit sur #calculs-marge → Copier l'ID

# Tes criteres de recherche
RECHERCHES = [
    {"marque": "ralph lauren", "taille": "M", "prix_max": 15},
    {"marque": "north face",   "taille": "M", "prix_max": 20},
    {"marque": "stone island", "taille": "M", "prix_max": 50},
    {"marque": "lacoste",      "taille": "M", "prix_max": 12},
    {"marque": "nike",         "taille": "M", "prix_max": 20},
]

# Prix de revente estimes par marque (min, max)
PRIX_REVENTE = {
    "ralph lauren": (30, 65),
    "north face":   (45, 90),
    "stone island": (80, 200),
    "lacoste":      (25, 60),
    "nike":         (20, 60),
    "adidas":       (20, 55),
    "levi's":       (25, 50),
    "tommy hilfiger": (25, 55),
}
# ============================================================

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)
tree = bot.tree

deja_vus = set()


def calcul_marge(prix_achat, prix_vente, frais_port=4.5):
    commission = prix_vente * 0.05
    protection = 0.70 if prix_vente < 50 else (0.95 if prix_vente < 100 else 1.40)
    frais_total = commission + protection + frais_port
    benefice = prix_vente - prix_achat - frais_total
    marge_pct = (benefice / prix_vente * 100) if prix_vente > 0 else 0
    multiplicateur = prix_vente / prix_achat if prix_achat > 0 else 0
    return {
        "benefice": round(benefice, 2),
        "marge_pct": round(marge_pct, 1),
        "multiplicateur": round(multiplicateur, 2),
        "frais_total": round(frais_total, 2),
    }


def verdict_marge(data):
    b = data["benefice"]
    m = data["multiplicateur"]
    if b <= 0:
        return "❌ Non rentable", discord.Color.red()
    elif m < 2:
        return "⚠️ Marge faible — vise x3 minimum", discord.Color.orange()
    elif m >= 5:
        return "🔥 Deal exceptionnel — fonce !", discord.Color.green()
    else:
        return "✅ Bon deal", discord.Color.green()


# ============================================================
# COMMANDE /marge
# ============================================================
@tree.command(name="marge", description="Calcule ta marge nette sur une revente")
@app_commands.describe(
    achat="Prix d'achat en euros",
    vente="Prix de vente prevu en euros",
    port="Frais de port (defaut: 4.5€)"
)
async def marge_cmd(interaction: discord.Interaction, achat: float, vente: float, port: float = 4.5):
    data = calcul_marge(achat, vente, port)
    label, color = verdict_marge(data)

    embed = discord.Embed(title="Calculateur de marge", color=color, timestamp=datetime.now())
    embed.add_field(name="Prix achat", value=f"{achat:.2f} €", inline=True)
    embed.add_field(name="Prix vente", value=f"{vente:.2f} €", inline=True)
    embed.add_field(name="Frais port", value=f"{port:.2f} €", inline=True)
    embed.add_field(name="Frais Vinted", value=f"{data['frais_total']:.2f} €", inline=True)
    embed.add_field(name="Benefice net", value=f"**{data['benefice']:.2f} €**", inline=True)
    embed.add_field(name="Multiplicateur", value=f"**x{data['multiplicateur']}**", inline=True)
    embed.add_field(name="Marge %", value=f"{data['marge_pct']}%", inline=True)
    embed.add_field(name="Verdict", value=label, inline=False)
    embed.set_footer(text="DealHunter Bot")
    await interaction.response.send_message(embed=embed)


# ============================================================
# COMMANDE /deal
# ============================================================
@tree.command(name="deal", description="Analyse si un article vaut le coup d'etre achete")
@app_commands.describe(
    marque="Marque de l'article",
    prix_achat="Prix auquel tu veux l'acheter",
    taille="Taille de l'article"
)
async def deal_cmd(interaction: discord.Interaction, marque: str, prix_achat: float, taille: str = "M"):
    marque_lower = marque.lower()
    revente = PRIX_REVENTE.get(marque_lower, (prix_achat * 2.5, prix_achat * 4))

    revente_min, revente_max = revente
    data_min = calcul_marge(prix_achat, revente_min)
    data_max = calcul_marge(prix_achat, revente_max)

    if data_max["benefice"] <= 0:
        color = discord.Color.red()
        verdict = "❌ Evite — meme au meilleur prix tu perds de l'argent"
    elif data_min["multiplicateur"] >= 3:
        color = discord.Color.green()
        verdict = "🔥 Excellent deal — achete sans hesiter"
    elif data_min["multiplicateur"] >= 2:
        color = discord.Color.blue()
        verdict = "✅ Bon deal — negocie un peu si tu peux"
    else:
        color = discord.Color.orange()
        verdict = "⚠️ Marge limite — cherche moins cher"

    embed = discord.Embed(
        title=f"Analyse deal — {marque.title()} taille {taille}",
        color=color,
        timestamp=datetime.now()
    )
    embed.add_field(name="Prix achat", value=f"{prix_achat:.2f} €", inline=True)
    embed.add_field(name="Revente estimee", value=f"{revente_min:.0f} € → {revente_max:.0f} €", inline=True)
    embed.add_field(name="Benefice net (min)", value=f"{data_min['benefice']:.2f} €", inline=True)
    embed.add_field(name="Benefice net (max)", value=f"{data_max['benefice']:.2f} €", inline=True)
    embed.add_field(name="Multiplicateur", value=f"x{data_min['multiplicateur']} → x{data_max['multiplicateur']}", inline=True)
    embed.add_field(name="Verdict", value=verdict, inline=False)
    embed.set_footer(text="DealHunter Bot")
    await interaction.response.send_message(embed=embed)


# ============================================================
# COMMANDE /alerte
# ============================================================
@tree.command(name="alerte", description="Ajoute une alerte de surveillance")
@app_commands.describe(
    marque="Marque a surveiller",
    prix_max="Prix maximum d'achat",
    taille="Taille recherchee"
)
async def alerte_cmd(interaction: discord.Interaction, marque: str, prix_max: float, taille: str = "M"):
    RECHERCHES.append({"marque": marque.lower(), "taille": taille, "prix_max": prix_max})
    embed = discord.Embed(
        title="Alerte ajoutee !",
        description=f"Je surveille maintenant **{marque.title()}** taille **{taille}** sous **{prix_max:.0f} €**",
        color=discord.Color.green(),
        timestamp=datetime.now()
    )
    embed.add_field(name="Prochaine verification", value="Dans moins de 15 minutes", inline=False)
    embed.set_footer(text="DealHunter Bot")
    await interaction.response.send_message(embed=embed)


# ============================================================
# COMMANDE /alertes
# ============================================================
@tree.command(name="alertes", description="Liste toutes tes alertes actives")
async def alertes_cmd(interaction: discord.Interaction):
    if not RECHERCHES:
        await interaction.response.send_message("Aucune alerte configuree. Utilise /alerte pour en ajouter !")
        return
    embed = discord.Embed(title="Alertes actives", color=discord.Color.blue(), timestamp=datetime.now())
    for i, r in enumerate(RECHERCHES):
        embed.add_field(
            name=f"Alerte {i+1}",
            value=f"{r['marque'].title()} — taille {r['taille']} — max {r['prix_max']:.0f} €",
            inline=False
        )
    embed.set_footer(text="DealHunter Bot")
    await interaction.response.send_message(embed=embed)


# ============================================================
# SURVEILLANCE AUTOMATIQUE VINTED (toutes les 15 min)
# ============================================================
@tasks.loop(minutes=15)
async def surveiller_vinted():
    salon = bot.get_channel(SALON_ALERTES_ID)
    if not salon:
        return

    async with aiohttp.ClientSession() as session:
        for recherche in RECHERCHES:
            try:
                marque = recherche["marque"]
                taille = recherche["taille"]
                prix_max = recherche["prix_max"]

                url = (
                    f"https://www.vinted.fr/api/v2/catalog/items"
                    f"?search_text={marque}+{taille}"
                    f"&price_to={prix_max}"
                    f"&order=newest_first"
                    f"&per_page=20"
                )
                headers = {"User-Agent": "Mozilla/5.0"}

                async with session.get(url, headers=headers) as resp:
                    if resp.status != 200:
                        continue
                    data = await resp.json()
                    items = data.get("items", [])

                    for item in items:
                        item_id = str(item.get("id", ""))
                        if item_id in deja_vus:
                            continue
                        deja_vus.add(item_id)

                        titre = item.get("title", "Article")
                        prix = float(item.get("price", {}).get("amount", 0))
                        lien = f"https://www.vinted.fr/items/{item_id}"

                        revente = PRIX_REVENTE.get(marque, (prix * 2.5, prix * 4))
                        data_marge = calcul_marge(prix, revente[0])
                        label, color = verdict_marge(data_marge)

                        if data_marge["multiplicateur"] < 2:
                            continue

                        embed = discord.Embed(
                            title=f"Nouveau deal detecte — {marque.title()}",
                            url=lien,
                            color=color,
                            timestamp=datetime.now()
                        )
                        embed.add_field(name="Article", value=titre, inline=False)
                        embed.add_field(name="Prix", value=f"{prix:.2f} €", inline=True)
                        embed.add_field(name="Benefice estime", value=f"{data_marge['benefice']:.2f} €", inline=True)
                        embed.add_field(name="Multiplicateur", value=f"x{data_marge['multiplicateur']}", inline=True)
                        embed.add_field(name="Verdict", value=label, inline=False)
                        embed.add_field(name="Lien", value=f"[Voir l'annonce]({lien})", inline=False)
                        embed.set_footer(text="DealHunter Bot — surveillance automatique")
                        await salon.send(embed=embed)
                        await asyncio.sleep(1)

            except Exception as e:
                print(f"Erreur surveillance {recherche['marque']}: {e}")
                continue


# ============================================================
# DEMARRAGE
# ============================================================
@bot.event
async def on_ready():
    print(f"Bot connecte : {bot.user}")
    await tree.sync()
    surveiller_vinted.start()
    salon = bot.get_channel(SALON_ALERTES_ID)
    if salon:
        await salon.send("DealHunter est en ligne ! Surveillance active toutes les 15 minutes.")


bot.run(TOKEN)
