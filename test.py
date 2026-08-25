import discord
import os
import sys
import asyncio
import yt_dlp
from discord.ext import commands

# ==========================================
# KONFIGURASI
# ==========================================
FILE_TOKEN = "token.txt"

if not os.path.exists(FILE_TOKEN):
    print("❌ ERROR: File token.txt tidak ditemukan!")
    sys.exit(1)

with open(FILE_TOKEN, "r", encoding="utf-8") as f:
    TOKEN = f.read().strip()

# ==========================================
# SETUP YOUTUBE & FFMPEG
# ==========================================
ytdl_flat_options = {
    'extract_flat': True,
    'quiet': True,
    'no_warnings': True,
    'default_search': 'auto'
}
ytdl_flat = yt_dlp.YoutubeDL(ytdl_flat_options)

ytdl_format_options = {
    'format': 'bestaudio/best',
    'noplaylist': True, 
    'quiet': True,
    'no_warnings': True,
    'source_address': '0.0.0.0'
}
ytdl = yt_dlp.YoutubeDL(ytdl_format_options)

ffmpeg_options = {
    'before_options': '-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5',
    'options': '-vn'
}

antrean_lagu = []

# ==========================================
# SETUP BOT DENGAN PREFIX "N"
# ==========================================
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="N", intents=intents)

# ==========================================
# LOGIKA PEMROSESAN LAGU
# ==========================================
async def proses_dan_putar(ctx):
    if len(antrean_lagu) == 0:
        return
    
    lagu = antrean_lagu.pop(0)
    url_asli = lagu['url']
    judul = lagu['title']

    try:
        loop = bot.loop
        data = await loop.run_in_executor(None, lambda: ytdl.extract_info(url_asli, download=False))
        song_url = data['url']

        def setelah_selesai(error):
            if error:
                print(f"Error memutar: {error}")
            coro = proses_dan_putar(ctx)
            bot.loop.create_task(coro)

        ctx.voice_client.play(discord.FFmpegPCMAudio(song_url, **ffmpeg_options), after=setelah_selesai)
        
        await ctx.send(f"🎶 **Sekarang Memutar:** {judul}")
        print(f"▶️ Memutar: {judul}")

    except Exception as e:
        await ctx.send(f"❌ Gagal memutar **{judul}**. Melompat ke lagu berikutnya...")
        print(f"Error putar {judul}: {e}")
        bot.loop.create_task(proses_dan_putar(ctx))

# ==========================================
# EVENTS & COMMANDS
# ==========================================
@bot.event
async def on_ready():
    print(f"✅ Bot {bot.user.name} berhasil online!")
    print("💡 Ketik 'Njoin' di Discord untuk memasukkan bot ke Voice Channel.")

@bot.command()
async def join(ctx):
    """(Njoin) Memasukkan bot ke Voice Channel tempat kamu berada"""
    if not ctx.author.voice:
        return await ctx.send("❌ Kamu harus masuk ke Voice Channel terlebih dahulu!")
    
    channel = ctx.author.voice.channel
    
    if ctx.voice_client is not None:
        return await ctx.voice_client.move_to(channel)

    try:
        await channel.connect()
        await ctx.send(f"🔊 Berhasil masuk ke: **{channel.name}**")
    except Exception as e:
        await ctx.send(f"❌ Gagal masuk ke VC: {e}")
        print(f"Error join VC: {e}")

@bot.command()
async def leave(ctx):
    """(Nleave) Mengeluarkan bot dari Voice Channel"""
    if ctx.voice_client:
        global antrean_lagu
        antrean_lagu.clear()
        await ctx.voice_client.disconnect()
        await ctx.send("👋 Berhasil keluar dari Voice Channel.")
    else:
        await ctx.send("❌ Bot sedang tidak berada di Voice Channel.")

@bot.command()
async def play(ctx, url: str):
    """(Nplay) Menambahkan lagu atau playlist ke antrean"""
    if not ctx.voice_client:
        return await ctx.send("❌ Bot belum masuk ke Voice Channel! Ketik **Njoin** dulu.")

    msg = await ctx.send("⏳ Mengambil informasi tautan...")

    try:
        loop = asyncio.get_event_loop()
        data = await loop.run_in_executor(None, lambda: ytdl_flat.extract_info(url, download=False))
        
        if 'entries' in data:
            entries = data['entries']
            for item in entries:
                if item:
                    video_url = item.get('url')
                    if not video_url.startswith('http'):
                        video_url = f"https://www.youtube.com/watch?v={item.get('id')}"
                    antrean_lagu.append({'url': video_url, 'title': item.get('title', 'Unknown')})
            
            await msg.edit(content=f"✅ **{len(entries)} lagu** ditambahkan ke antrean dari playlist!")
        else:
            video_url = data.get('url', data.get('original_url', url))
            judul = data.get('title', 'Unknown')
            antrean_lagu.append({'url': video_url, 'title': judul})
            
            await msg.edit(content=f"✅ Ditambahkan ke antrean: **{judul}**")

        if not ctx.voice_client.is_playing():
            bot.loop.create_task(proses_dan_putar(ctx))

    except Exception as e:
        await msg.edit(content="❌ Gagal mendapatkan info link YouTube.")
        print(e)

@bot.command()
async def skip(ctx):
    """(Nskip) Melewati lagu yang sedang berputar"""
    if ctx.voice_client and ctx.voice_client.is_playing():
        ctx.voice_client.stop()
        await ctx.send("⏭️ Lagu dilewati.")
    else:
        await ctx.send("⚠️ Tidak ada lagu yang sedang diputar.")

@bot.command()
async def queue(ctx):
    """(Nqueue) Melihat daftar antrean lagu"""
    if len(antrean_lagu) == 0:
        return await ctx.send("📭 Antrean saat ini kosong.")

    teks = "**📋 Daftar Antrean:**\n"
    for i, lagu in enumerate(antrean_lagu[:10]):
        teks += f"`{i+1}.` {lagu['title']}\n"
    
    if len(antrean_lagu) > 10:
        teks += f"\n*...dan {len(antrean_lagu) - 10} lagu lainnya.*"
        
    await ctx.send(teks)

@bot.command()
async def stop(ctx):
    """(Nstop) Menghentikan musik dan membersihkan antrean"""
    global antrean_lagu
    antrean_lagu.clear()
    
    if ctx.voice_client and ctx.voice_client.is_playing():
        ctx.voice_client.stop()
        
    await ctx.send("🛑 Musik dihentikan dan antrean dibersihkan.")

if __name__ == "__main__":
    bot.run(TOKEN)
