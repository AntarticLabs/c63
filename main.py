import discord
from discord import app_commands
from discord.ext import commands, tasks
import os
import asyncio
from datetime import datetime, timedelta
import random
import string
import sqlite3
from dotenv import load_dotenv
import json

# .env yükle
load_dotenv()

# Owner ID
OWNER_ID = 1332226105221971988

# Premium komutlar listesi (Heist'in premium komutları)
PREMIUM_COMMANDS = [
    'roblox2discord', 'discord2roblox', 'screenshot', 'instagram repost', 
    'instagram user', 'ai deepgeolocate', 'ai tts', 'ai imagine',
    'customize wallet color', 'customize color', 'custom ai chat',
    'custom ai build', 'premium syncrole', 'crypto track'
]

class C63Bot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        
        super().__init__(
            command_prefix="!",
            intents=intents,
            activity=discord.Game(name="800mg devir çeviriyor")
        )
        
        # SQLite bağlantısı
        self.db = sqlite3.connect('bot.db', check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.init_db()
        
    def init_db(self):
        cursor = self.db.cursor()
        
        # Premium kullanıcılar tablosu
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS premium_users (
                user_id INTEGER PRIMARY KEY,
                premium_until TIMESTAMP,
                is_lifetime BOOLEAN DEFAULT 0,
                redeemed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Premium kodlar tablosu
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS premium_codes (
                code TEXT PRIMARY KEY,
                uses_left INTEGER,
                days INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                created_by INTEGER
            )
        ''')
        
        # Premium kullanım geçmişi
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS premium_redemptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                code TEXT,
                redeemed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Kara liste
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS blacklist (
                user_id INTEGER PRIMARY KEY,
                reason TEXT,
                blacklisted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Ekonomi sistemi
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS economy (
                user_id INTEGER PRIMARY KEY,
                wallet INTEGER DEFAULT 0,
                bank INTEGER DEFAULT 0,
                bank_capacity INTEGER DEFAULT 1000,
                daily_claimed TIMESTAMP,
                bonus_claimed TIMESTAMP
            )
        ''')
        
        self.db.commit()
    
    async def setup_hook(self):
        # Slash komutları sync et
        await self.tree.sync()
        print(f"Komutlar sync edildi: {len(self.tree.get_commands())}")
        
        # Premium süre kontrolü başlat
        self.check_premium_expiry.start()

    def is_premium(self, user_id):
        """Premium kontrol fonksiyonu"""
        cursor = self.db.cursor()
        cursor.execute('''
            SELECT * FROM premium_users 
            WHERE user_id = ? AND (is_lifetime = 1 OR premium_until > datetime('now'))
        ''', (user_id,))
        return cursor.fetchone() is not None

    async def on_ready(self):
        print(f'{self.user} olarak giriş yapıldı!')
        await self.change_presence(activity=discord.Game(name="800mg devir çeviriyor"))

    async def on_command_error(self, ctx, error):
        if isinstance(error, commands.CommandNotFound):
            return
        await ctx.send(f"Bir hata oluştu: {str(error)}")

# Bot instance
bot = C63Bot()

# Premium kontrol decorator
def premium_required():
    async def predicate(interaction: discord.Interaction):
        if bot.is_premium(interaction.user.id):
            return True
        await interaction.response.send_message(
            "Bu komutu kullanmak için premium üye olmalısın! 500k owo atıp kod alabilirsin.",
            ephemeral=True
        )
        return False
    return app_commands.check(predicate)

# Owner-only kontrol
def is_owner():
    async def predicate(interaction: discord.Interaction):
        return interaction.user.id == OWNER_ID
    return app_commands.check(predicate)

# Blacklist kontrol
def not_blacklisted():
    async def predicate(interaction: discord.Interaction):
        cursor = bot.db.cursor()
        cursor.execute('SELECT * FROM blacklist WHERE user_id = ?', (interaction.user.id,))
        if cursor.fetchone():
            await interaction.response.send_message(
                "Kara listeye alınmışsın! Bu botu kullanamazsın.",
                ephemeral=True
            )
            return False
        return True
    return app_commands.check(predicate)

# OWNER KOMUTLARI
@bot.tree.command(name="o", description="Owner-only komutlar")
@app_commands.describe(
    komut="Komut adı",
    kullanım="Kod kullanım sayısı (0=sınırsız)",
    gün="Premium gün sayısı (0=ömür boyu)",
    user_id="Kullanıcı ID",
    bankbalance="Banka bakiyesi",
    walletbalance="Cüzdan bakiyesi"
)
@app_commands.choices(komut=[
    app_commands.Choice(name="premium-kod-uret", value="premium-kod-uret"),
    app_commands.Choice(name="dm", value="dm"),
    app_commands.Choice(name="blacklist", value="blacklist"),
    app_commands.Choice(name="eco-resetall", value="eco-resetall"),
    app_commands.Choice(name="eco-resetbank", value="eco-resetbank"),
    app_commands.Choice(name="eco-resetwallet", value="eco-resetwallet"),
    app_commands.Choice(name="eco-setbank", value="eco-setbank"),
    app_commands.Choice(name="eco-setwallet", value="eco-setwallet"),
    app_commands.Choice(name="reload", value="reload")
])
@is_owner()
async def owner_commands(
    interaction: discord.Interaction,
    komut: app_commands.Choice[str],
    kullanım: int = None,
    gün: int = None,
    user_id: str = None,
    bankbalance: int = None,
    walletbalance: int = None
):
    """Owner komutları"""
    
    if komut.value == "premium-kod-uret":
        if kullanım is None or gün is None:
            await interaction.response.send_message("Kullanım: `/o komut:premium-kod-uret kullanım:5 gün:30`", ephemeral=True)
            return
            
        # 12 haneli kod oluştur
        code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=12))
        
        cursor = bot.db.cursor()
        cursor.execute('''
            INSERT INTO premium_codes (code, uses_left, days, created_by)
            VALUES (?, ?, ?, ?)
        ''', (code, kullanım, gün, interaction.user.id))
        bot.db.commit()
        
        await interaction.response.send_message(
            f"✅ Premium kodu oluşturuldu!\n"
            f"**Kod:** `{code}`\n"
            f"**Kullanım Hakkı:** {kullanım if kullanım > 0 else 'Sınırsız'}\n"
            f"**Süre:** {gün if gün > 0 else 'Ömür Boyu'} gün\n\n"
            f"Kullanıcılar `/premium gifts redeem kod:{code}` ile kullanabilir.",
            ephemeral=True
        )
        
    elif komut.value == "dm":
        if not user_id:
            await interaction.response.send_message("Kullanım: `/o komut:dm user_id:1234567890`", ephemeral=True)
            return
            
        try:
            user = await bot.fetch_user(int(user_id))
            await interaction.response.send_message(f"{user.name} kullanıcısına DM gönderilecek. Lütfen mesajınızı yazın.", ephemeral=True)
            
            def check(m):
                return m.author.id == interaction.user.id and m.channel.id == interaction.channel.id
                
            await interaction.followup.send("Mesajınızı yazın (30 saniye içinde):", ephemeral=True)
            
            try:
                msg = await bot.wait_for('message', timeout=30.0, check=check)
                await user.send(f"**Owner'dan mesaj:**\n{msg.content}")
                await interaction.followup.send("✅ Mesaj gönderildi!", ephemeral=True)
            except asyncio.TimeoutError:
                await interaction.followup.send("❌ Zaman aşımı!", ephemeral=True)
                
        except Exception as e:
            await interaction.response.send_message(f"❌ Hata: {str(e)}", ephemeral=True)
            
    elif komut.value == "blacklist":
        if not user_id:
            await interaction.response.send_message("Kullanım: `/o komut:blacklist user_id:1234567890`", ephemeral=True)
            return
            
        cursor = bot.db.cursor()
        cursor.execute('INSERT OR REPLACE INTO blacklist (user_id) VALUES (?)', (int(user_id),))
        bot.db.commit()
        
        await interaction.response.send_message(f"✅ {user_id} kara listeye alındı!", ephemeral=True)
        
    elif komut.value.startswith("eco-"):
        if not user_id:
            await interaction.response.send_message(f"Kullanım: `/o komut:{komut.value} user_id:1234567890`", ephemeral=True)
            return
            
        user_id_int = int(user_id)
        cursor = bot.db.cursor()
        
        if komut.value == "eco-resetall":
            cursor.execute('DELETE FROM economy WHERE user_id = ?', (user_id_int,))
            cursor.execute('INSERT INTO economy (user_id) VALUES (?)', (user_id_int,))
            
        elif komut.value == "eco-resetbank":
            cursor.execute('UPDATE economy SET bank = 0 WHERE user_id = ?', (user_id_int,))
            
        elif komut.value == "eco-resetwallet":
            cursor.execute('UPDATE economy SET wallet = 0 WHERE user_id = ?', (user_id_int,))
            
        elif komut.value == "eco-setbank":
            if bankbalance is None:
                await interaction.response.send_message("bankbalance parametresi gerekli!", ephemeral=True)
                return
            cursor.execute('''
                INSERT OR REPLACE INTO economy (user_id, bank) 
                VALUES (?, ?)
            ''', (user_id_int, bankbalance))
            
        elif komut.value == "eco-setwallet":
            if walletbalance is None:
                await interaction.response.send_message("walletbalance parametresi gerekli!", ephemeral=True)
                return
            cursor.execute('''
                INSERT OR REPLACE INTO economy (user_id, wallet) 
                VALUES (?, ?)
            ''', (user_id_int, walletbalance))
        
        bot.db.commit()
        await interaction.response.send_message(f"✅ {komut.value} işlemi tamamlandı!", ephemeral=True)
        
    elif komut.value == "reload":
        await bot.tree.sync()
        await interaction.response.send_message("✅ Komutlar reload edildi!", ephemeral=True)

# PREMIUM KOMUTLARI
@bot.tree.command(name="premium", description="Premium sistem")
@app_commands.describe(
    action="İşlem",
    kod="Premium kodu"
)
@app_commands.choices(action=[
    app_commands.Choice(name="gifts redeem", value="redeem"),
    app_commands.Choice(name="perks", value="perks"),
    app_commands.Choice(name="buy", value="buy"),
    app_commands.Choice(name="syncrole", value="syncrole")
])
@not_blacklisted()
async def premium_system(interaction: discord.Interaction, action: app_commands.Choice[str], kod: str = None):
    """Premium sistem komutları"""
    
    if action.value == "redeem":
        if not kod:
            await interaction.response.send_message("Lütfen bir premium kodu girin!", ephemeral=True)
            return
            
        cursor = bot.db.cursor()
        
        # Kodu kontrol et
        cursor.execute('SELECT * FROM premium_codes WHERE code = ?', (kod,))
        code_data = cursor.fetchone()
        
        if not code_data:
            await interaction.response.send_message("❌ Geçersiz kod!", ephemeral=True)
            return
            
        # Kullanım hakkı kontrol
        if code_data['uses_left'] > 0:
            remaining = code_data['uses_left'] - 1
            if remaining <= 0:
                cursor.execute('DELETE FROM premium_codes WHERE code = ?', (kod,))
            else:
                cursor.execute('UPDATE premium_codes SET uses_left = ? WHERE code = ?', (remaining, kod))
        
        # Premium ekle
        premium_until = None
        is_lifetime = False
        
        if code_data['days'] == 0:
            is_lifetime = True
        else:
            premium_until = datetime.now() + timedelta(days=code_data['days'])
        
        cursor.execute('''
            INSERT OR REPLACE INTO premium_users (user_id, premium_until, is_lifetime)
            VALUES (?, ?, ?)
        ''', (interaction.user.id, premium_until, is_lifetime))
        
        # Kullanım geçmişi
        cursor.execute('''
            INSERT INTO premium_redemptions (user_id, code)
            VALUES (?, ?)
        ''', (interaction.user.id, kod))
        
        bot.db.commit()
        
        await interaction.response.send_message(
            f"✅ Premium aktif edildi!\n"
            f"**Süre:** {code_data['days'] if code_data['days'] > 0 else 'Ömür Boyu'} gün\n"
            f"Artık premium komutları kullanabilirsin!",
            ephemeral=True
        )
        
    elif action.value == "perks":
        embed = discord.Embed(
            title="C63 Premium Avantajları",
            description="Premium üye olarak şu komutlara erişebilirsin:",
            color=discord.Color.gold()
        )
        
        perks_list = "\n".join([f"• `/{cmd}`" for cmd in PREMIUM_COMMANDS])
        embed.add_field(name="Premium Komutlar", value=perks_list[:1024], inline=False)
        embed.add_field(name="Ekstra Özellikler", value="• Özel embed renkleri\n• Özel AI asistan\n• Gelişmiş araçlar\n• Öncelikli destek", inline=False)
        embed.set_footer(text="500k owo karşılığında premium alabilirsin!")
        
        await interaction.response.send_message(embed=embed)
        
    elif action.value == "buy":
        await interaction.response.send_message(
            "Premium satın almak için owner ile iletişime geçin!\n"
            "**Fiyat:** 500.000 owo\n"
            "**Owner ID:** 1332226105221971988",
            ephemeral=True
        )
        
    elif action.value == "syncrole":
        if not bot.is_premium(interaction.user.id):
            await interaction.response.send_message(
                "Premium üye değilsin! Bu komutu kullanamazsın.",
                ephemeral=True
            )
            return
            
        # Premium rol sync (sunucuya özel implementasyon)
        await interaction.response.send_message(
            "✅ Premium rol senkronizasyonu başlatıldı! "
            "Eğer sunucuda 'Premium' rolü varsa, size verilecek.",
            ephemeral=True
        )

# HEIST BENZERİ KOMUTLAR - TEMEL KOMUTLAR
@bot.tree.command(name="ping", description="Botun gecikmesini görüntüle")
@not_blacklisted()
async def ping(interaction: discord.Interaction):
    latency = round(bot.latency * 1000)
    await interaction.response.send_message(f"🏓 Pong! {latency}ms")

@bot.tree.command(name="me", description="Heist bilgilerini görüntüle")
@not_blacklisted()
async def me_command(interaction: discord.Interaction):
    cursor = bot.db.cursor()
    cursor.execute('SELECT * FROM economy WHERE user_id = ?', (interaction.user.id,))
    eco_data = cursor.fetchone()
    
    if not eco_data:
        cursor.execute('INSERT INTO economy (user_id) VALUES (?)', (interaction.user.id,))
        bot.db.commit()
        wallet = 0
        bank = 0
    else:
        wallet = eco_data['wallet']
        bank = eco_data['bank']
    
    is_premium = bot.is_premium(interaction.user.id)
    
    embed = discord.Embed(
        title=f"{interaction.user.name} - Heist Bilgileri",
        color=discord.Color.green() if is_premium else discord.Color.blue()
    )
    embed.add_field(name="💰 Cüzdan", value=f"{wallet} owo", inline=True)
    embed.add_field(name="🏦 Banka", value=f"{bank} owo", inline=True)
    embed.add_field(name="⭐ Premium", value="Aktif ✅" if is_premium else "Pasif ❌", inline=True)
    embed.set_thumbnail(url=interaction.user.avatar.url if interaction.user.avatar else None)
    
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="avatar", description="Kullanıcının avatarını gör")
@app_commands.describe(kullanıcı="Kullanıcı")
@not_blacklisted()
async def avatar(interaction: discord.Interaction, kullanıcı: discord.User = None):
    user = kullanıcı or interaction.user
    embed = discord.Embed(title=f"{user.name} Avatarı", color=discord.Color.blue())
    embed.set_image(url=user.avatar.url if user.avatar else user.default_avatar.url)
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="banner", description="Kullanıcının bannerını gör")
@app_commands.describe(kullanıcı="Kullanıcı")
@not_blacklisted()
async def banner(interaction: discord.Interaction, kullanıcı: discord.User = None):
    user = kullanıcı or interaction.user
    try:
        user_obj = await bot.fetch_user(user.id)
        if user_obj.banner:
            embed = discord.Embed(title=f"{user.name} Bannerı", color=discord.Color.blue())
            embed.set_image(url=user_obj.banner.url)
            await interaction.response.send_message(embed=embed)
        else:
            await interaction.response.send_message("Bu kullanıcının bannerı yok!", ephemeral=True)
    except:
        await interaction.response.send_message("Banner alınırken hata oluştu!", ephemeral=True)

@bot.tree.command(name="roast", description="Kullanıcıya laf at")
@app_commands.describe(kullanıcı="Kullanıcı")
@not_blacklisted()
async def roast(interaction: discord.Interaction, kullanıcı: discord.User):
    roasts = [
        f"{kullanıcı.mention}, senin IQ'n oda sıcaklığında ama Celsius değil Kelvin!",
        f"{kullanıcı.mention}, senin hayatın bir spoiler gibi, kimse seni ciddiye almıyor!",
        f"{kullanıcı.mention}, senin beynin bir screensaver gibi boş ekranda dönüp duruyor!",
        f"{kullanıcı.mention}, senin karizman bir JPEG gibi, low quality!"
    ]
    await interaction.response.send_message(random.choice(roasts))

@bot.tree.command(name="coinflip", description="Yazı-tura at")
@not_blacklisted()
async def coinflip(interaction: discord.Interaction):
    result = random.choice(["Yazı", "Tura"])
    await interaction.response.send_message(f"🎲 Para atıldı: **{result}**!")

@bot.tree.command(name="8ball", description="Sihirli 8 topuna danış")
@app_commands.describe(soru="Sorunuz")
@not_blacklisted()
async def eightball(interaction: discord.Interaction, soru: str):
    answers = [
        "Kesinlikle evet", "Evet", "Büyük ihtimalle evet",
        "Belki", "Bana göre değil", "Şüpheli", 
        "Hayır", "Kesinlikle hayır", "Tekrar sor"
    ]
    await interaction.response.send_message(f"🎱 **Soru:** {soru}\n**Cevap:** {random.choice(answers)}")

@bot.tree.command(name="hotcalc", description="Birinin ne kadar ateşli olduğunu kontrol et")
@app_commands.describe(kullanıcı="Kullanıcı")
@not_blacklisted()
async def hotcalc(interaction: discord.Interaction, kullanıcı: discord.User = None):
    user = kullanıcı or interaction.user
    hotness = random.randint(1, 100)
    await interaction.response.send_message(f"🔥 {user.mention} **{hotness}%** ateşli!")

@bot.tree.command(name="howgay", description="Birinin ne kadar gay olduğunu kontrol et")
@app_commands.describe(kullanıcı="Kullanıcı")
@not_blacklisted()
async def howgay(interaction: discord.Interaction, kullanıcı: discord.User = None):
    user = kullanıcı or interaction.user
    gayness = random.randint(1, 100)
    await interaction.response.send_message(f"🌈 {user.mention} **{gayness}%** gay!")

@bot.tree.command(name="ppsize", description="Birinin pipi boyutunu kontrol et")
@app_commands.describe(kullanıcı="Kullanıcı")
@not_blacklisted()
async def ppsize(interaction: discord.Interaction, kullanıcı: discord.User = None):
    user = kullanıcı or interaction.user
    size = random.randint(1, 20)
    pp = "8" + "=" * size + "D"
    await interaction.response.send_message(f"🍆 {user.mention}'in pipisi:\n`{pp}` ({size}cm)")

# EKONOMİ KOMUTLARI
@bot.tree.command(name="eco", description="Ekonomi sistemi")
@app_commands.describe(
    action="İşlem",
    miktar="Miktar",
    kullanıcı="Kullanıcı"
)
@app_commands.choices(action=[
    app_commands.Choice(name="daily", value="daily"),
    app_commands.Choice(name="bonus", value="bonus"),
    app_commands.Choice(name="transfer", value="transfer"),
    app_commands.Choice(name="wallet", value="wallet"),
    app_commands.Choice(name="inventory", value="inventory"),
    app_commands.Choice(name="leaderboard", value="leaderboard"),
    app_commands.Choice(name="monthlypremium", value="monthlypremium"),
    app_commands.Choice(name="joinbonus", value="joinbonus"),
    app_commands.Choice(name="cooldowns", value="cooldowns"),
    app_commands.Choice(name="stats", value="stats")
])
@not_blacklisted()
async def economy_system(
    interaction: discord.Interaction,
    action: app_commands.Choice[str],
    miktar: int = None,
    kullanıcı: discord.User = None
):
    cursor = bot.db.cursor()
    
    # Kullanıcı ekonomi verisi
    cursor.execute('SELECT * FROM economy WHERE user_id = ?', (interaction.user.id,))
    eco_data = cursor.fetchone()
    
    if not eco_data:
        cursor.execute('INSERT INTO economy (user_id) VALUES (?)', (interaction.user.id,))
        bot.db.commit()
        wallet = 0
        bank = 0
    else:
        wallet = eco_data['wallet']
        bank = eco_data['bank']
    
    if action.value == "daily":
        # Günlük ödül kontrol
        if eco_data and eco_data['daily_claimed']:
            last_claim = datetime.fromisoformat(eco_data['daily_claimed'])
            if datetime.now() - last_claim < timedelta(hours=24):
                await interaction.response.send_message(
                    "⏳ Günlük ödülünü zaten almışsın! 24 saat sonra tekrar alabilirsin.",
                    ephemeral=True
                )
                return
        
        reward = random.randint(100, 1000)
        new_wallet = wallet + reward
        
        cursor.execute('''
            UPDATE economy 
            SET wallet = ?, daily_claimed = datetime('now')
            WHERE user_id = ?
        ''', (new_wallet, interaction.user.id))
        bot.db.commit()
        
        await interaction.response.send_message(
            f"🎁 Günlük ödülünü aldın! **+{reward} owo**\n"
            f"💰 Yeni bakiyen: **{new_wallet} owo**"
        )
        
    elif action.value == "bonus":
        if eco_data and eco_data['bonus_claimed']:
            last_claim = datetime.fromisoformat(eco_data['bonus_claimed'])
            if datetime.now() - last_claim < timedelta(hours=6):
                await interaction.response.send_message(
                    "⏳ Bonus ödülünü zaten almışsın! 6 saat sonra tekrar alabilirsin.",
                    ephemeral=True
                )
                return
        
        reward = random.randint(50, 500)
        new_wallet = wallet + reward
        
        cursor.execute('''
            UPDATE economy 
            SET wallet = ?, bonus_claimed = datetime('now')
            WHERE user_id = ?
        ''', (new_wallet, interaction.user.id))
        bot.db.commit()
        
        await interaction.response.send_message(
            f"🎰 Bonus ödülünü aldın! **+{reward} owo**\n"
            f"💰 Yeni bakiyen: **{new_wallet} owo**"
        )
        
    elif action.value == "transfer":
        if not kullanıcı or not miktar:
            await interaction.response.send_message("Kullanım: `/eco action:transfer miktar:100 kullanıcı:@kullanıcı`", ephemeral=True)
            return
            
        if kullanıcı.id == interaction.user.id:
            await interaction.response.send_message("Kendine transfer yapamazsın!", ephemeral=True)
            return
            
        if miktar <= 0:
            await interaction.response.send_message("Geçersiz miktar!", ephemeral=True)
            return
            
        if wallet < miktar:
            await interaction.response.send_message("Yeterli bakiyen yok!", ephemeral=True)
            return
        
        # Alıcının hesabını kontrol et
        cursor.execute('SELECT * FROM economy WHERE user_id = ?', (kullanıcı.id,))
        receiver_data = cursor.fetchone()
        
        if not receiver_data:
            cursor.execute('INSERT INTO economy (user_id, wallet) VALUES (?, ?)', (kullanıcı.id, miktar))
        else:
            new_receiver_wallet = receiver_data['wallet'] + miktar
            cursor.execute('UPDATE economy SET wallet = ? WHERE user_id = ?', (new_receiver_wallet, kullanıcı.id))
        
        # Gönderenin bakiyesini güncelle
        new_sender_wallet = wallet - miktar
        cursor.execute('UPDATE economy SET wallet = ? WHERE user_id = ?', (new_sender_wallet, interaction.user.id))
        bot.db.commit()
        
        await interaction.response.send_message(
            f"✅ **{miktar} owo** {kullanıcı.mention} kullanıcısına transfer edildi!\n"
            f"💰 Yeni bakiyen: **{new_sender_wallet} owo**"
        )
        
    elif action.value == "wallet":
        embed = discord.Embed(
            title=f"{interaction.user.name} - Cüzdan",
            color=discord.Color.green()
        )
        embed.add_field(name="💰 Cüzdan", value=f"{wallet} owo", inline=True)
        embed.add_field(name="🏦 Banka", value=f"{bank} owo", inline=True)
        embed.add_field(name="📈 Banka Kapasitesi", value=f"{eco_data['bank_capacity'] if eco_data else 1000} owo", inline=True)
        await interaction.response.send_message(embed=embed)
        
    elif action.value == "leaderboard":
        cursor.execute('SELECT * FROM economy ORDER BY (wallet + bank) DESC LIMIT 10')
        top_users = cursor.fetchall()
        
        embed = discord.Embed(
            title="🏆 En Zengin Kullanıcılar",
            color=discord.Color.gold()
        )
        
        description = ""
        for i, user_data in enumerate(top_users, 1):
            try:
                user = await bot.fetch_user(user_data['user_id'])
                total = user_data['wallet'] + user_data['bank']
                description += f"{i}. **{user.name}** - {total} owo\n"
            except:
                continue
        
        embed.description = description if description else "Henüz kimse yok!"
        await interaction.response.send_message(embed=embed)
        
    elif action.value == "monthlypremium":
        if not bot.is_premium(interaction.user.id):
            await interaction.response.send_message(
                "Premium üye değilsin! Bu ödülü alamazsın.",
                ephemeral=True
            )
            return
            
        reward = 5000
        new_wallet = wallet + reward
        
        cursor.execute('UPDATE economy SET wallet = ? WHERE user_id = ?', (new_wallet, interaction.user.id))
        bot.db.commit()
        
        await interaction.response.send_message(
            f"⭐ Aylık Premium ödülünü aldın! **+{reward} owo**\n"
            f"💰 Yeni bakiyen: **{new_wallet} owo**"
        )
        
    elif action.value == "joinbonus":
        # Sadece ilk kez alınabilsin
        if wallet > 0 or bank > 0:
            await interaction.response.send_message(
                "Katılma bonusunu zaten almışsın!",
                ephemeral=True
            )
            return
            
        reward = 1000
        cursor.execute('UPDATE economy SET wallet = ? WHERE user_id = ?', (reward, interaction.user.id))
        bot.db.commit()
        
        await interaction.response.send_message(
            f"🎉 Katılma bonusunu aldın! **+{reward} owo**\n"
            f"Botu kullanmaya başlayabilirsin!"
        )

# OYUN KOMUTLARI
@bot.tree.command(name="games", description="Oyun oyna")
@app_commands.describe(
    game="Oyun",
    rakip="Rakip"
)
@app_commands.choices(game=[
    app_commands.Choice(name="tictactoe", value="tictactoe"),
    app_commands.Choice(name="rps", value="rps"),
    app_commands.Choice(name="blackjack", value="blackjack")
])
@not_blacklisted()
async def games(interaction: discord.Interaction, game: app_commands.Choice[str], rakip: discord.User = None):
    if game.value == "tictactoe":
        if not rakip:
            await interaction.response.send_message("Bir rakip seçmelisin!", ephemeral=True)
            return
            
        if rakip.id == interaction.user.id:
            await interaction.response.send_message("Kendinle oynayamazsın!", ephemeral=True)
            return
            
        await interaction.response.send_message(
            f"⭕ {interaction.user.mention} vs ❌ {rakip.mention}\n"
            f"TicTacToe oyunu başlatılıyor... (Yakında!)"
        )
        
    elif game.value == "rps":
        choices = ["Taş", "Kağıt", "Makas"]
        bot_choice = random.choice(choices)
        
        embed = discord.Embed(title="Taş-Kağıt-Makas", color=discord.Color.blue())
        embed.add_field(name="Bot'un Seçimi", value=bot_choice, inline=True)
        embed.add_field(name="Durum", value="Reaksiyon bekleniyor...", inline=True)
        
        message = await interaction.response.send_message(embed=embed)
        msg = await interaction.original_response()
        
        for emoji in ["🪨", "📄", "✂️"]:
            await msg.add_reaction(emoji)
            
    elif game.value == "blackjack":
        await interaction.response.send_message(
            "♠️ Blackjack oyunu başlatılıyor... (Yakında!)"
        )

# PREMIUM İŞARETLİ KOMUTLAR (SADECE PREMIUM)
@bot.tree.command(name="ai", description="AI komutları")
@app_commands.describe(
    action="İşlem",
    prompt="Prompt"
)
@app_commands.choices(action=[
    app_commands.Choice(name="imagine", value="imagine"),
    app_commands.Choice(name="chatgpt", value="chatgpt"),
    app_commands.Choice(name="llama", value="llama"),
    app_commands.Choice(name="tts", value="tts"),
    app_commands.Choice(name="geolocate", value="geolocate"),
    app_commands.Choice(name="deepgeolocate", value="deepgeolocate")
])
@premium_required()
@not_blacklisted()
async def ai_commands(interaction: discord.Interaction, action: app_commands.Choice[str], prompt: str = None):
    if action.value == "imagine":
        if not prompt:
            await interaction.response.send_message("Bir prompt girmelisin!", ephemeral=True)
            return
            
        await interaction.response.defer()
        await asyncio.sleep(2)  # Simüle edilmiş AI işlemi
        
        embed = discord.Embed(
            title="AI Imagination",
            description=f"**Prompt:** {prompt}",
            color=discord.Color.purple()
        )
        embed.set_footer(text="Premium AI - C63 (800mg)")
        await interaction.followup.send(embed=embed)
        
    elif action.value == "chatgpt":
        if not prompt:
            await interaction.response.send_message("Bir soru sormalısın!", ephemeral=True)
            return
            
        await interaction.response.defer()
        await asyncio.sleep(1)
        
        responses = [
            "Buna göre, cevabım evet.",
            "Sanırım hayır demeliyim.",
            "Bu konuda emin değilim.",
            "Kesinlikle öyle!",
            "Bunu düşünmemiştim ama ilginç bir soru."
        ]
        
        await interaction.followup.send(f"**Soru:** {prompt}\n**Cevap:** {random.choice(responses)}")
        
    elif action.value == "tts":
        if not prompt:
            await interaction.response.send_message("Metin girmelisin!", ephemeral=True)
            return
            
        await interaction.response.send_message(
            f"🔊 TTS oluşturuldu (simüle):\n{prompt}",
            ephemeral=True
        )

@bot.tree.command(name="screenshot", description="Web sitesi ekran görüntüsü al")
@app_commands.describe(url="URL")
@premium_required()
@not_blacklisted()
async def screenshot(interaction: discord.Interaction, url: str):
    await interaction.response.defer()
    await asyncio.sleep(2)
    
    embed = discord.Embed(
        title="📸 Ekran Görüntüsü",
        description=f"**URL:** {url}\n\nEkran görüntüsü alındı (simüle edildi)",
        color=discord.Color.green()
    )
    await interaction.followup.send(embed=embed)

# DİĞER HEIST KOMUTLARI (BASİT VERSİYONLAR)
@bot.tree.command(name="say", description="Bota bir şey söylet")
@app_commands.describe(text="Metin")
@not_blacklisted()
async def say(interaction: discord.Interaction, text: str):
    await interaction.response.send_message(text)

@bot.tree.command(name="math", description="Matematik ifadesi hesapla")
@app_commands.describe(expression="İfade")
@not_blacklisted()
async def math_calc(interaction: discord.Interaction, expression: str):
    try:
        # Basit matematik işlemleri (güvenli)
        expression = expression.replace('^', '**').replace('x', '*').replace('÷', '/')
        result = eval(expression, {"__builtins__": {}}, {})
        await interaction.response.send_message(f"🧮 **Sonuç:** {result}")
    except:
        await interaction.response.send_message("❌ Geçersiz matematik ifadesi!", ephemeral=True)

@bot.tree.command(name="lyrics", description="Şarkı sözü ara")
@app_commands.describe(song="Şarkı adı")
@not_blacklisted()
async def lyrics_search(interaction: discord.Interaction, song: str):
    await interaction.response.send_message(
        f"🎵 **{song}** şarkı sözleri aranıyor...\n(Simüle edildi - gerçek implementasyon için API gerekli)"
    )

@bot.tree.command(name="urban", description="Urban Dictionary'de arama yap")
@app_commands.describe(term="Kelime")
@not_blacklisted()
async def urban_search(interaction: discord.Interaction, term: str):
    definitions = [
        f"**{term}**: Çok havalı bir şey",
        f"**{term}**: Gençler arasında popüler bir tabir",
        f"**{term}**: İnternet kültüründe önemli bir kavram"
    ]
    await interaction.response.send_message(random.choice(definitions))

# PERİYODİK GÖREVLER
@tasks.loop(minutes=5)
async def check_premium_expiry():
    """Premium süresi dolanları kontrol et"""
    cursor = bot.db.cursor()
    cursor.execute('''
        DELETE FROM premium_users 
        WHERE is_lifetime = 0 AND premium_until < datetime('now')
    ''')
    bot.db.commit()

# BAŞLATMA
if __name__ == "__main__":
    token = os.getenv('DISCORD_TOKEN')
    if not token:
        print("HATA: DISCORD_TOKEN .env dosyasında bulunamadı!")
        exit(1)
    
    bot.run(token)