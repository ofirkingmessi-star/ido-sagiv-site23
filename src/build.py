# בונה את index.html מ-src.html: מטמיע את התמונות (assets/) ואת הסרטון (assets/story.mp4) כ-base64
import base64, re, os
D = os.path.dirname(os.path.abspath(__file__))
s = open(os.path.join(D, 'src.html'), encoding='utf-8').read()
MIME = {'webp': 'image/webp', 'jpg': 'image/jpeg', 'png': 'image/png'}
def asset(m):
    n = m.group(1)
    b = base64.b64encode(open(os.path.join(D, 'assets', n), 'rb').read()).decode()
    return f'data:{MIME[n.rsplit(".", 1)[1]]};base64,{b}'
s = re.sub(r'\{\{ASSET:([^}]+)\}\}', asset, s)
s = s.replace('{{VIDEO}}', base64.b64encode(open(os.path.join(D, 'assets', 'story.mp4'), 'rb').read()).decode())
assert '{{' not in s, 'נשאר שם זמני'
open(os.path.join(D, 'index.html'), 'w', encoding='utf-8').write(s)
print('index.html', round(len(s.encode()) / 1e6, 2), 'MB')
