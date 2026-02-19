import yt_dlp
import os, asyncio, psutil

async def get_info(url):
    try:
        opts = {
            'quiet': True, 
            'no_warnings': True, 
            'extract_flat': 'in_playlist', # חשוב לזיהוי פלייליסטים
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            loop = asyncio.get_event_loop()
            info = await loop.run_in_executor(None, lambda: ydl.extract_info(url, download=False))
            
            # בדיקה אם זה פלייליסט
            if 'entries' in info:
                return {
                    'type': 'playlist',
                    'title': info.get('title'),
                    'entries': info['entries'],
                    'url': url
                }

            formats = []
            seen_res = set()
            for f in info.get('formats', []):
                h = f.get('height')
                if h and h >= 360 and h not in seen_res and f.get('vcodec') != 'none':
                    size = f.get('filesize') or f.get('filesize_approx') or 0
                    formats.append({'height': h, 'format_id': f['format_id'], 'size': f"{size // 1048576}MB"})
                    seen_res.add(h)
            
            return {
                'type': 'video',
                'title': info.get('title', 'Social Media Post'),
                'duration': info.get('duration_string', 'N/A'),
                'thumb': info.get('thumbnail'),
                'url': url,
                'uploader': info.get('uploader', 'Unknown Source'),
                'formats': sorted(formats, key=lambda x: x['height'], reverse=True)[:4]
            }
    except Exception as e:
        print(f"Info Error: {e}")
        return None

async def download_media(url, format_id=None, mode='video'):
    opts = {
        'format': f"{format_id}+bestaudio/best" if format_id else "bestvideo+bestaudio/best",
        'outtmpl': 'downloads/%(title)s.%(ext)s',
        'merge_output_format': 'mp4',
        'quiet': True,
        'writethumbnail': True,
    }
    if mode == 'audio':
        opts.update({
            'format': 'bestaudio/best',
            'postprocessors': [{'key': 'FFmpegExtractAudio', 'preferredcodec': 'mp3', 'preferredquality': '192'},
                               {'key': 'FFmpegMetadata'}, {'key': 'EmbedThumbnail'}],
        })

    def run():
        with yt_dlp.YoutubeDL(opts) as ydl:
            res = ydl.extract_info(url, download=True)
            path = ydl.prepare_filename(res)
            return os.path.splitext(path)[0] + (".mp3" if mode == 'audio' else ".mp4")

    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, run)

async def search_youtube(query):
    opts = {'quiet': True, 'extract_flat': True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        loop = asyncio.get_event_loop()
        info = await loop.run_in_executor(None, lambda: ydl.extract_info(f"ytsearch5:{query}", download=False))
        return info['entries']

def get_system_status():
    usage = psutil.disk_usage('/')
    return {'free': f"{usage.free // (1024**3)}GB", 'total': f"{usage.total // (1024**3)}GB", 'cpu': f"{psutil.cpu_percent()}%"}
