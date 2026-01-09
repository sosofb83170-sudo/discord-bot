import discord
from discord import app_commands
from discord.ext import commands, tasks
from datetime import datetime, timedelta
import asyncio
import json
import os

# ============================================
# CONFIGURATION - À MODIFIER
# ============================================
TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_ID = 1382014351187382332  # ID de votre serveur Discord (pour sync rapide)
REVIEW_CHANNEL_ID = 1453787171625373729  # ID du salon pour les reviews (/proof)

# ============================================
# COULEURS POUR LES EMBEDS
# ============================================
COLOR_SUCCESS = 0x00FF00  # Vert
COLOR_ERROR = 0xFF0000    # Rouge
COLOR_INFO = 0x3498DB     # Bleu
COLOR_WARNING = 0xFFA500  # Orange
COLOR_REVIEW = 0x2F3136   # Gris foncé Discord (pour reviews)

# ============================================
# FICHIERS DE DONNÉES JSON
# ============================================
BLACKLIST_FILE = "blacklist.json"
WHITELIST_FILE = "whitelist.json"
TEMPBANS_FILE = "tempbans.json"
WARNINGS_FILE = "warnings.json"

# ============================================
# FONCTIONS UTILITAIRES - GESTION JSON
# ============================================
def load_json(filename):
    """
    Charge un fichier JSON et retourne son contenu.
    Si le fichier n'existe pas, retourne un dictionnaire vide.
    """
    if os.path.exists(filename):
        with open(filename, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

def save_json(filename, data):
    """
    Sauvegarde des données dans un fichier JSON avec indentation.
    """
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

# ============================================
# FONCTIONS UTILITAIRES - CRÉATION D'EMBEDS
# ============================================
def create_embed(title, description, color=COLOR_INFO, footer_text="Mod Bot • Système de Modération"):
    """
    Crée un embed Discord stylé avec les paramètres donnés.
    
    Args:
        title: Titre de l'embed
        description: Description/contenu de l'embed
        color: Couleur de l'embed (hex int)
        footer_text: Texte du footer
    
    Returns:
        discord.Embed: L'embed créé
    """
    embed = discord.Embed(
        title=title,
        description=description,
        color=color,
        timestamp=datetime.utcnow()
    )
    embed.set_footer(text=footer_text)
    return embed

# ============================================
# INITIALISATION DU BOT
# ============================================
# Configuration des intents (permissions du bot)
intents = discord.Intents.default()
intents.message_content = True  # Lire le contenu des messages
intents.members = True          # Accès aux informations des membres
intents.guilds = True           # Accès aux informations des serveurs

# Création du bot avec un préfixe (non utilisé pour les slash commands)
bot = commands.Bot(command_prefix="!", intents=intents)

# ============================================
# CHARGEMENT DES DONNÉES AU DÉMARRAGE
# ============================================
# Chargement de tous les fichiers JSON en mémoire
blacklist = load_json(BLACKLIST_FILE)
whitelist = load_json(WHITELIST_FILE)
tempbans = load_json(TEMPBANS_FILE)
warnings = load_json(WARNINGS_FILE)

# ============================================
# FONCTIONS UTILITAIRES - VÉRIFICATIONS
# ============================================
def is_blacklisted(user_id: int) -> bool:
    """Vérifie si un utilisateur est dans la blacklist"""
    return str(user_id) in blacklist

def is_whitelisted(user_id: int) -> bool:
    """Vérifie si un utilisateur est dans la whitelist"""
    return str(user_id) in whitelist

async def check_blacklist(interaction: discord.Interaction) -> bool:
    """
    Vérifie si l'utilisateur peut exécuter une commande.
    Si blacklisté et non whitelisté, refuse l'accès.
    
    Returns:
        bool: True si autorisé, False si refusé
    """
    if is_blacklisted(interaction.user.id) and not is_whitelisted(interaction.user.id):
        embed = create_embed(
            "❌ Accès Refusé",
            "Vous êtes blacklisté et ne pouvez pas utiliser les commandes du bot.",
            COLOR_ERROR
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return False
    return True

# ============================================
# ÉVÉNEMENTS DU BOT
# ============================================
@bot.event
async def on_ready():
    """
    Événement déclenché quand le bot est connecté et prêt.
    Synchronise les commandes slash et démarre les tâches.
    """
    print("=" * 50)
    print(f"✅ Bot connecté avec succès !")
    print(f"📝 Nom du bot : {bot.user.name}")
    print(f"🆔 ID du bot : {bot.user.id}")
    print(f"🌐 Serveurs connectés : {len(bot.guilds)}")
    print("=" * 50)
    
    # Démarrage de la tâche de vérification des tempbans
    if not check_tempbans.is_running():
        check_tempbans.start()
        print("⏰ Tâche de vérification des tempbans démarrée")
    
    # Synchronisation des commandes slash
    try:
        guild = discord.Object(id=GUILD_ID)
        bot.tree.copy_global_to(guild=guild)
        await bot.tree.sync(guild=guild)
        print(f"✅ Commandes slash synchronisées sur le serveur {GUILD_ID}")
    except Exception as e:
        print(f"❌ Erreur lors de la synchronisation des commandes : {e}")
    
    print("=" * 50)
    print("🚀 Le bot est maintenant opérationnel !")
    print("=" * 50)

# ============================================
# TÂCHE AUTOMATIQUE - VÉRIFICATION TEMPBANS
# ============================================
@tasks.loop(minutes=1)
async def check_tempbans():
    """
    Tâche qui s'exécute toutes les minutes pour vérifier
    si des tempbans ont expiré et débannir automatiquement.
    """
    current_time = datetime.utcnow()
    expired_bans = []
    
    # Parcourir tous les tempbans actifs
    for user_id, ban_data in tempbans.items():
        unban_time = datetime.fromisoformat(ban_data['unban_time'])
        
        # Si le tempban a expiré
        if current_time >= unban_time:
            expired_bans.append(user_id)
            
            # Tenter de débannir l'utilisateur
            guild = bot.get_guild(ban_data['guild_id'])
            if guild:
                try:
                    user = await bot.fetch_user(int(user_id))
                    await guild.unban(user, reason="Tempban expiré automatiquement")
                    print(f"✅ Tempban expiré : {user.name} (ID: {user_id}) débanni")
                except discord.NotFound:
                    print(f"⚠️ Utilisateur {user_id} introuvable (déjà débanni?)")
                except Exception as e:
                    print(f"❌ Erreur lors du débannissement de {user_id} : {e}")
    
    # Nettoyer les tempbans expirés de la base de données
    for user_id in expired_bans:
        del tempbans[user_id]
    
    # Sauvegarder si des changements ont été effectués
    if expired_bans:
        save_json(TEMPBANS_FILE, tempbans)
        print(f"💾 {len(expired_bans)} tempban(s) nettoyé(s) de la base de données")

# ============================================
# COMMANDE : /proof (Système de Reviews)
# ============================================
@bot.tree.command(
    name="proof",
    description="Poster une review d'un utilisateur avec rating et image"
)
@app_commands.describe(
    user="L'utilisateur à reviewer",
    description="Description de la review",
    rating="Note de 1 à 5 étoiles",
    image_url="URL de l'image (optionnel, lien direct)"
)
@app_commands.choices(rating=[
    app_commands.Choice(name="⭐ (1/5)", value=1),
    app_commands.Choice(name="⭐⭐ (2/5)", value=2),
    app_commands.Choice(name="⭐⭐⭐ (3/5)", value=3),
    app_commands.Choice(name="⭐⭐⭐⭐ (4/5)", value=4),
    app_commands.Choice(name="⭐⭐⭐⭐⭐ (5/5)", value=5),
])
async def proof_command(
    interaction: discord.Interaction,
    user: discord.User,
    description: str,
    rating: app_commands.Choice[int],
    image_url: str = None
):
    """
    Commande pour poster une review stylée d'un utilisateur.
    """
    # Vérification blacklist
    if not await check_blacklist(interaction):
        return
    
    # Récupération du salon de destination
    channel = bot.get_channel(REVIEW_CHANNEL_ID)
    
    # Vérification que le salon existe
    if channel is None:
        await interaction.response.send_message(
            "❌ Salon de review introuvable. Vérifiez `REVIEW_CHANNEL_ID` dans la configuration.",
            ephemeral=True
        )
        return
    
    # Conversion du rating en étoiles
    stars = "⭐" * rating.value
    
    # Création de l'embed de review
    embed = discord.Embed(
        title=f"Review from @{user.name}",
        description=f"{description}\n\n**Rating:** {stars} ({rating.value}/5)",
        color=COLOR_REVIEW,
        timestamp=datetime.utcnow()
    )
    
    # Ajout de l'avatar de l'utilisateur en thumbnail
    embed.set_thumbnail(url=user.display_avatar.url)
    
    # Ajout de l'image si fournie
    if image_url:
        embed.set_image(url=image_url)
    
    # Footer personnalisé
    embed.set_footer(
        text="Developed by La Zone GFX",
        icon_url=bot.user.display_avatar.url
    )
    
    # Ajout d'informations supplémentaires
    embed.add_field(
        name="👤 Utilisateur",
        value=user.mention,
        inline=True
    )
    embed.add_field(
        name="📝 Posté par",
        value=interaction.user.mention,
        inline=True
    )
    
    try:
        # Envoi de l'embed dans le salon configuré
        await channel.send(embed=embed)
        
        # Confirmation à l'utilisateur
        await interaction.response.send_message(
            f"✅ Review postée avec succès dans {channel.mention}!",
            ephemeral=True
        )
        
    except discord.HTTPException as e:
        # Gestion des erreurs (URL invalide, permissions, etc.)
        await interaction.response.send_message(
            f"❌ Erreur lors de l'envoi de la review : {str(e)}",
            ephemeral=True
        )

# ============================================
# COMMANDE : /embed (Création d'embeds personnalisés)
# ============================================
@bot.tree.command(name="embed", description="Envoyer un message embed personnalisé")
@app_commands.describe(
    titre="Titre de l'embed",
    description="Description de l'embed",
    couleur="Couleur en hexadécimal (ex: #FF0000 pour rouge)",
    image_url="URL de l'image (optionnel)",
    footer="Texte du footer (optionnel)"
)
@app_commands.checks.has_permissions(administrator=True)
async def embed_command(
    interaction: discord.Interaction,
    titre: str,
    description: str,
    couleur: str = "#3498DB",
    image_url: str = None,
    footer: str = None
):
    """
    Permet aux administrateurs de créer des embeds personnalisés.
    """
    # Vérification blacklist
    if not await check_blacklist(interaction):
        return
    
    # Conversion de la couleur hexadécimale en entier
    try:
        color_int = int(couleur.replace("#", ""), 16)
    except ValueError:
        color_int = COLOR_INFO
    
    # Création de l'embed
    embed = discord.Embed(
        title=titre,
        description=description,
        color=color_int,
        timestamp=datetime.utcnow()
    )
    
    # Ajout de l'image si fournie
    if image_url:
        embed.set_image(url=image_url)
    
    # Ajout du footer personnalisé ou par défaut
    if footer:
        embed.set_footer(text=footer)
    else:
        embed.set_footer(text="Mod Bot • Système de Modération")
    
    # Envoi de l'embed
    await interaction.response.send_message("✅ Embed envoyé avec succès !", ephemeral=True)
    await interaction.channel.send(embed=embed)

# ============================================
# COMMANDE : /bl (Blacklist)
# ============================================
@bot.tree.command(name="bl", description="Ajouter un utilisateur à la blacklist")
@app_commands.describe(
    user="L'utilisateur à blacklister",
    raison="Raison de la blacklist"
)
@app_commands.checks.has_permissions(administrator=True)
async def blacklist_command(
    interaction: discord.Interaction,
    user: discord.User,
    raison: str = "Aucune raison spécifiée"
):
    """
    Ajoute un utilisateur à la blacklist pour l'empêcher d'utiliser le bot.
    """
    user_id = str(user.id)
    
    # Vérifier si déjà blacklisté
    if user_id in blacklist:
        embed = create_embed(
            "⚠️ Déjà Blacklisté",
            f"{user.mention} est déjà dans la blacklist.",
            COLOR_WARNING
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    # Ajouter à la blacklist
    blacklist[user_id] = {
        "username": str(user),
        "raison": raison,
        "date": datetime.utcnow().isoformat(),
        "moderateur": str(interaction.user)
    }
    save_json(BLACKLIST_FILE, blacklist)
    
    # Confirmation
    embed = create_embed(
        "✅ Utilisateur Blacklisté",
        f"**Utilisateur:** {user.mention}\n**Raison:** {raison}\n**Modérateur:** {interaction.user.mention}",
        COLOR_SUCCESS
    )
    await interaction.response.send_message(embed=embed)

# ============================================
# COMMANDE : /wl (Whitelist)
# ============================================
@bot.tree.command(name="wl", description="Retirer un utilisateur de la blacklist")
@app_commands.describe(user="L'utilisateur à whitelister")
@app_commands.checks.has_permissions(administrator=True)
async def whitelist_command(interaction: discord.Interaction, user: discord.User):
    """
    Retire un utilisateur de la blacklist et l'ajoute à la whitelist.
    """
    user_id = str(user.id)
    
    # Vérifier si blacklisté
    if user_id not in blacklist:
        embed = create_embed(
            "⚠️ Non Blacklisté",
            f"{user.mention} n'est pas dans la blacklist.",
            COLOR_WARNING
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    # Retirer de la blacklist
    del blacklist[user_id]
    save_json(BLACKLIST_FILE, blacklist)
    
    # Ajouter à la whitelist
    whitelist[user_id] = {
        "username": str(user),
        "date": datetime.utcnow().isoformat(),
        "moderateur": str(interaction.user)
    }
    save_json(WHITELIST_FILE, whitelist)
    
    # Confirmation
    embed = create_embed(
        "✅ Utilisateur Whitelisté",
        f"{user.mention} a été retiré de la blacklist et ajouté à la whitelist.",
        COLOR_SUCCESS
    )
    await interaction.response.send_message(embed=embed)

# ============================================
# COMMANDE : /lock (Verrouillage de salon)
# ============================================
@bot.tree.command(name="lock", description="Verrouiller un salon")
@app_commands.describe(salon="Le salon à verrouiller (optionnel, défaut: salon actuel)")
@app_commands.checks.has_permissions(manage_channels=True)
async def lock_command(
    interaction: discord.Interaction,
    salon: discord.TextChannel = None
):
    """
    Verrouille un salon en retirant les permissions d'envoi pour @everyone.
    """
    # Vérification blacklist
    if not await check_blacklist(interaction):
        return
    
    # Utiliser le salon actuel si non spécifié
    channel = salon or interaction.channel
    
    # Retirer les permissions d'envoi pour @everyone
    await channel.set_permissions(
        interaction.guild.default_role,
        send_messages=False,
        reason=f"Salon verrouillé par {interaction.user}"
    )
    
    # Confirmation
    embed = create_embed(
        "🔒 Salon Verrouillé",
        f"{channel.mention} a été verrouillé par {interaction.user.mention}.\nLes membres ne peuvent plus envoyer de messages.",
        COLOR_INFO
    )
    await interaction.response.send_message(embed=embed)

# ============================================
# COMMANDE : /unlock (Déverrouillage de salon)
# ============================================
@bot.tree.command(name="unlock", description="Déverrouiller un salon")
@app_commands.describe(salon="Le salon à déverrouiller (optionnel, défaut: salon actuel)")
@app_commands.checks.has_permissions(manage_channels=True)
async def unlock_command(
    interaction: discord.Interaction,
    salon: discord.TextChannel = None
):
    """
    Déverrouille un salon en restaurant les permissions d'envoi pour @everyone.
    """
    # Vérification blacklist
    if not await check_blacklist(interaction):
        return
    
    # Utiliser le salon actuel si non spécifié
    channel = salon or interaction.channel
    
    # Restaurer les permissions d'envoi pour @everyone
    await channel.set_permissions(
        interaction.guild.default_role,
        send_messages=None,
        reason=f"Salon déverrouillé par {interaction.user}"
    )
    
    # Confirmation
    embed = create_embed(
        "🔓 Salon Déverrouillé",
        f"{channel.mention} a été déverrouillé par {interaction.user.mention}.\nLes membres peuvent à nouveau envoyer des messages.",
        COLOR_SUCCESS
    )
    await interaction.response.send_message(embed=embed)

# ============================================
# COMMANDE : /ban (Bannissement définitif)
# ============================================
@bot.tree.command(name="ban", description="Bannir un utilisateur définitivement")
@app_commands.describe(
    user="L'utilisateur à bannir",
    raison="Raison du bannissement"
)
@app_commands.checks.has_permissions(ban_members=True)
async def ban_command(
    interaction: discord.Interaction,
    user: discord.User,
    raison: str = "Aucune raison spécifiée"
):
    """
    Bannit définitivement un utilisateur du serveur.
    """
    # Vérification blacklist
    if not await check_blacklist(interaction):
        return
    
    try:
        # Bannir l'utilisateur
        await interaction.guild.ban(user, reason=raison)
        
        # Confirmation
        embed = create_embed(
            "🔨 Utilisateur Banni",
            f"**Utilisateur:** {user.mention} ({user.name})\n**Raison:** {raison}\n**Modérateur:** {interaction.user.mention}",
            COLOR_ERROR
        )
        await interaction.response.send_message(embed=embed)
        
    except discord.Forbidden:
        embed = create_embed(
            "❌ Erreur de Permission",
            "Je n'ai pas la permission de bannir cet utilisateur.\nVérifiez la hiérarchie des rôles.",
            COLOR_ERROR
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

# ============================================
# COMMANDE : /tempban (Bannissement temporaire)
# ============================================
@bot.tree.command(name="tempban", description="Bannir temporairement un utilisateur")
@app_commands.describe(
    user="L'utilisateur à bannir",
    duree="Durée du ban (ex: 30m, 2h, 7d)",
    raison="Raison du bannissement"
)
@app_commands.checks.has_permissions(ban_members=True)
async def tempban_command(
    interaction: discord.Interaction,
    user: discord.User,
    duree: str,
    raison: str = "Aucune raison spécifiée"
):
    """
    Bannit temporairement un utilisateur.
    Le bot le débannira automatiquement après la durée spécifiée.
    """
    # Vérification blacklist
    if not await check_blacklist(interaction):
        return
    
    # Parser la durée
    try:
        if duree.endswith('m'):
            delta = timedelta(minutes=int(duree[:-1]))
        elif duree.endswith('h'):
            delta = timedelta(hours=int(duree[:-1]))
        elif duree.endswith('d'):
            delta = timedelta(days=int(duree[:-1]))
        else:
            raise ValueError
    except ValueError:
        embed = create_embed(
            "❌ Format de Durée Invalide",
            "Utilisez le format: `30m` (minutes), `2h` (heures), `7d` (jours)",
            COLOR_ERROR
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    # Calculer le moment du débannissement
    unban_time = datetime.utcnow() + delta
    
    try:
        # Bannir l'utilisateur
        await interaction.guild.ban(user, reason=f"Tempban: {raison}")
        
        # Sauvegarder le tempban dans la base de données
        tempbans[str(user.id)] = {
            "username": str(user),
            "unban_time": unban_time.isoformat(),
            "raison": raison,
            "guild_id": interaction.guild.id,
            "moderateur": str(interaction.user)
        }
        save_json(TEMPBANS_FILE, tempbans)
        
        # Confirmation avec timestamp Discord
        embed = create_embed(
            "⏱️ Tempban Appliqué",
            f"**Utilisateur:** {user.mention} ({user.name})\n"
            f"**Durée:** {duree}\n"
            f"**Débannissement:** <t:{int(unban_time.timestamp())}:R>\n"
            f"**Raison:** {raison}\n"
            f"**Modérateur:** {interaction.user.mention}",
            COLOR_WARNING
        )
        await interaction.response.send_message(embed=embed)
        
    except discord.Forbidden:
        embed = create_embed(
            "❌ Erreur de Permission",
            "Je n'ai pas la permission de bannir cet utilisateur.",
            COLOR_ERROR
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

# ============================================
# COMMANDE : /kick (Expulsion)
# ============================================
@bot.tree.command(name="kick", description="Expulser un utilisateur du serveur")
@app_commands.describe(
    user="L'utilisateur à expulser",
    raison="Raison de l'expulsion"
)
@app_commands.checks.has_permissions(kick_members=True)
async def kick_command(
    interaction: discord.Interaction,
    user: discord.Member,
    raison: str = "Aucune raison spécifiée"
):
    """
    Expulse un utilisateur du serveur (peut revenir avec une invitation).
    """
    # Vérification blacklist
    if not await check_blacklist(interaction):
        return
    
    try:
        # Expulser l'utilisateur
        await interaction.guild.kick(user, reason=raison)
        
        # Confirmation
        embed = create_embed(
            "👢 Utilisateur Expulsé",
            f"**Utilisateur:** {user.mention} ({user.name})\n**Raison:** {raison}\n**Modérateur:** {interaction.user.mention}",
            COLOR_WARNING
        )
        await interaction.response.send_message(embed=embed)
        
    except discord.Forbidden:
        embed = create_embed(
            "❌ Erreur de Permission",
            "Je n'ai pas la permission d'expulser cet utilisateur.",
            COLOR_ERROR
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

# ============================================
# COMMANDE : /mute (Timeout)
# ============================================
@bot.tree.command(name="mute", description="Empêcher un utilisateur de parler temporairement")
@app_commands.describe(
    user="L'utilisateur à mute",
    duree="Durée du mute (ex: 10m, 1h, 7d)",
    raison="Raison du mute"
)
@app_commands.checks.has_permissions(moderate_members=True)
async def mute_command(
    interaction: discord.Interaction,
    user: discord.Member,
    duree: str,
    raison: str = "Aucune raison spécifiée"
):
    """
    Applique un timeout à un utilisateur (Discord native timeout).
    """
    # Vérification blacklist
    if not await check_blacklist(interaction):
        return
    
    # Parser la durée
    try:
        if duree.endswith('m'):
            delta = timedelta(minutes=int(duree[:-1]))
        elif duree.endswith('h'):
            delta = timedelta(hours=int(duree[:-1]))
        elif duree.endswith('d'):
            delta = timedelta(days=int(duree[:-1]))
        else:
            raise ValueError
        
        # Vérifier que la durée ne dépasse pas 28 jours (limite Discord)
        if delta > timedelta(days=28):
            raise ValueError("Maximum 28 jours")
            
    except ValueError as e:
        embed = create_embed(
            "❌ Format de Durée Invalide",
            f"Utilisez le format: `10m`, `1h`, `7d` (maximum 28 jours)\n{str(e)}",
            COLOR_ERROR
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        return
    
    try:
        # Appliquer le timeout
        await user.timeout(delta, reason=raison)
        until_time = datetime.utcnow() + delta
        
        # Confirmation
        embed = create_embed(
            "🔇 Utilisateur Mute",
            f"**Utilisateur:** {user.mention}\n"
            f"**Durée:** {duree}\n"
            f"**Fin du mute:** <t:{int(until_time.timestamp())}:R>\n"
            f"**Raison:** {raison}\n"
            f"**Modérateur:** {interaction.user.mention}",
            COLOR_WARNING
        )
        await interaction.response.send_message(embed=embed)
        
    except discord.Forbidden:
        embed = create_embed(
            "❌ Erreur de Permission",
            "Je n'ai pas la permission de mute cet utilisateur.",
            COLOR_ERROR
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

# ============================================
# COMMANDE : /unmute (Retrait du timeout)
# ============================================
@bot.tree.command(name="unmute", description="Retirer le mute d'un utilisateur")
@app_commands.describe(user="L'utilisateur à unmute")
@app_commands.checks.has_permissions(moderate_members=True)
async def unmute_command(interaction: discord.Interaction, user: discord.Member):
    """
    Retire le timeout d'un utilisateur.
    """
    # Vérification blacklist
    if not await check_blacklist(interaction):
        return
    
    try:
        # Retirer le timeout
        await user.timeout(None, reason=f"Unmute par {interaction.user}")
        
        # Confirmation
        embed = create_embed(
            "🔊 Utilisateur Unmute",
            f"{user.mention} peut à nouveau parler dans le serveur.",
            COLOR_SUCCESS
        )
        await interaction.response.send_message(embed=embed)
        
    except discord.Forbidden:
        embed = create_embed(
            "❌ Erreur de Permission",
            "Je n'ai pas la permission de unmute cet utilisateur.",
            COLOR_ERROR
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

# ============================================
# COMMANDE : /warn (Avertissement)
# ============================================# ============================================
# LANCEMENT DU BOT
# ============================================
if __name__ == "__main__":
    bot.run(TOKEN)
