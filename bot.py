import asyncio
import os
import discord
from discord.ext import commands
import imageio_ffmpeg
import yt_dlp


YTDL_OPTIONS = {
    'format': 'bestaudio/best',
    'noplaylist': True,
    'quiet': True,
    'default_search': 'ytsearch',
    'source_address': '0.0.0.0',
}

FFMPEG_OPTIONS = {
    'before_options': '-nostdin -reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5',
    'options': '-vn',
}


class MusicBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.voice_states = True
        super().__init__(command_prefix='!', intents=intents)
        self.ytdl = yt_dlp.YoutubeDL(YTDL_OPTIONS)
        self.ffmpeg_executable = imageio_ffmpeg.get_ffmpeg_exe()

    async def extract_track(self, query: str) -> dict:
        loop = asyncio.get_running_loop()
        data = await loop.run_in_executor(None, lambda: self.ytdl.extract_info(query, download=False))

        if not data:
            raise ValueError('No tracks found.')

        if 'entries' in data:
            data = next((entry for entry in data['entries'] if entry), None)

        if not data:
            raise ValueError('No tracks found.')

        return data


bot = MusicBot()


@bot.event
async def on_ready():
    print(f'Logged in as {bot.user.name} (ID: {bot.user.id})')
    print('Bot is fully ready to take commands!')


@bot.command()
async def play(ctx, *, search: str):
    if not ctx.author.voice:
        return await ctx.send('❌ You must be in a voice channel to use this command!')

    try:
        if not ctx.voice_client:
            voice_client = await ctx.author.voice.channel.connect()
        else:
            voice_client = ctx.voice_client
            if voice_client.channel != ctx.author.voice.channel:
                await voice_client.move_to(ctx.author.voice.channel)

        if voice_client.is_playing():
            voice_client.stop()

        track = await bot.extract_track(search)
        stream_url = track.get('url')

        if not stream_url:
            return await ctx.send('❌ Could not resolve an audio stream for that track.')

        source = discord.FFmpegPCMAudio(
            stream_url,
            executable=bot.ffmpeg_executable,
            **FFMPEG_OPTIONS,
        )
        voice_client.play(source)
        title = track.get('title', 'Unknown title')
        await ctx.send(f'▶️ Now playing: **{title}**')
    except Exception as e:
        print(f'Play command error: {e}')
        await ctx.send(f'❌ Error: {e}')


@bot.command()
async def stop(ctx):
    if ctx.voice_client:
        if ctx.voice_client.is_playing():
            ctx.voice_client.stop()
        await ctx.voice_client.disconnect()
        await ctx.send('⏹️ Stopped the music and disconnected.')
    else:
        await ctx.send('❌ I am not connected to a voice channel.')


@bot.command()
async def pause(ctx):
    if ctx.voice_client and ctx.voice_client.is_playing():
        ctx.voice_client.pause()
        await ctx.send('⏸️ Music paused.')
    else:
        await ctx.send('❌ No music is currently playing.')


@bot.command()
async def resume(ctx):
    if ctx.voice_client and ctx.voice_client.is_paused():
        ctx.voice_client.resume()
        await ctx.send('▶️ Music resumed.')
    else:
        await ctx.send('❌ No paused music to resume.')


@bot.command()
async def skip(ctx):
    if ctx.voice_client and ctx.voice_client.is_playing():
        ctx.voice_client.stop()
        await ctx.send('⏭️ Skipped the current track.')
    else:
        await ctx.send('❌ I am not connected to a voice channel.')


token = os.getenv('DISCORD_TOKEN')

if not token:
    raise RuntimeError('DISCORD_TOKEN is not set')

bot.run(token)