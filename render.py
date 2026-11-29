import base64,io,json,os,re,random,subprocess,sys,tempfile,urllib.request,urllib.parse,ipaddress,socket,wave
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
W,H=1080,1920
P={'wine':((59,26,44),(12,8,16),(240,181,190)),'gold':((62,44,20),(11,12,15),(234,198,123)),'blue':((24,48,76),(7,12,24),(171,205,235))}
F='/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf'; S='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
def ff(args): subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y']+args,check=True,timeout=240)
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
def download(url,path):
    u=urllib.parse.urlsplit(url)
    if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment or u.port not in (None,443): raise ValueError('URL HTTPS direta obrigatória')
    for a in socket.getaddrinfo(u.hostname,443,type=socket.SOCK_STREAM):
        if not ipaddress.ip_address(a[4][0]).is_global: raise ValueError('Endereço não público')
    with urllib.request.build_opener(NoRedirect).open(urllib.request.Request(url,headers={'User-Agent':'AutoMusic-Reels/1.2'}),timeout=20) as r,open(path,'wb') as f:
        n=0
        while True:
            b=r.read(65536)
            if not b: break
            n+=len(b)
            if n>50*1024*1024: raise ValueError('Limite de 50 MB')
            f.write(b)
def wrap(d,s,f,width):
    rows=[];line=''
    for w in s.split():
        if d.textlength(w,font=f)>width: raise ValueError('Palavra longa')
        q=(line+' '+w).strip()
        if line and d.textlength(q,font=f)>width: rows.append(line);line=w
        else: line=q
    if line: rows.append(line)
    return rows
def render(j,out):
    duration,mode,start,theme=[j[k] for k in ('duration','mode','start','theme')]
    if not re.fullmatch('[a-f0-9]{32}',j['id']) or (type(duration)!=int or not (10<=duration<=120 if mode=='meta' else duration in (15,30,60))) or mode not in ('silent','meta','own') or theme not in P or type(start)!=int or not 0<=start<=999999: raise ValueError('Configuração inválida')
    for k,n in [('phrase',500),('category',100),('profile',150),('handle',150),('song',350)]:
        if not isinstance(j[k],str) or len(j[k])>n: raise ValueError('Texto inválido')
    if not j['phrase'].strip(): raise ValueError('Frase vazia')
    if j.get('background','classic')!='classic':
        from cinematic import render_cinematic
        return render_cinematic(j,out)
    a,b,c=P[theme]; im=Image.new('RGB',(W,H)); d=ImageDraw.Draw(im)
    for y in range(H):
        t=y/(H-1);d.line((0,y,W,y),fill=tuple(round(a[k]*(1-t)+b[k]*t) for k in range(3)))
    rng=random.Random(37)
    for _ in range(115):
        x,y,r=rng.randint(40,1040),rng.randint(50,1870),rng.choice([1,2,3,5]); d.ellipse((x-r,y-r,x+r,y+r),fill=tuple(int(b[k]*.55+c[k]*.45) for k in range(3)))
    def center(s,y,f,col):
        while d.textlength(s,font=f)>820 and len(s)>1: s=s[:-2]+'…'
        d.text((W//2,y),s,font=f,fill=col,anchor='mm')
    logo=None; pos=j.get('logo_position','none')
    if pos not in ('top','corner','end','none'): raise ValueError('Posição da logo inválida')
    if pos!='none':
        encoded=j.get('logo_b64','')
        if not isinstance(encoded,str) or len(encoded)>56000: raise ValueError('Logo inválida')
        with Image.open(io.BytesIO(base64.b64decode(encoded,validate=True))) as src:
            if src.format!='WEBP' or max(src.size)>600: raise ValueError('Formato ou tamanho da logo inválido')
            logo=src.convert('RGBA')
    def place(target,logo,size,x,y):
        asset=logo.resize((size,round(size*logo.height/logo.width)),Image.Resampling.LANCZOS)
        target.paste(asset,(x-asset.width//2,y-asset.height//2),asset)
    background=im.copy() if logo else None
    small=ImageFont.truetype(S,35);sub=ImageFont.truetype(S,30)
    if logo and pos=='top': place(im,logo,290,540,345); category_y=530; line_y=575
    elif logo and pos=='corner': place(im,logo,190,200,260);center(j['profile'],390,small,c);category_y=465;line_y=510
    else: center(j['profile'],250,small,c);category_y=345;line_y=410
    center(j['category'].upper(),category_y,sub,c);d.line((430,line_y,650,line_y),fill=c,width=3)
    for size in range(78,29,-3):
        f=ImageFont.truetype(F,size)
        try: rows=wrap(d,j['phrase'],f,810)
        except ValueError: continue
        step=int(size*1.38)
        if len(rows)*step<=(620 if logo and pos in ('top','corner') else 680): break
    else: raise ValueError('Frase não cabe no layout')
    y=920-(len(rows)-1)*step/2
    for row in rows: center(row,y,f,(255,245,238));y+=step
    d.line((440,1390,640,1390),fill=c,width=2)
    if j['song']:
        for i,row in enumerate(wrap(d,j['song'],sub,760)[:3]):center(row,1450+i*42,sub,c)
    center(j['handle'],1610,small,(235,225,225))
    end=None
    if logo:
        end=background;place(end,logo,450,540,790)
        d=ImageDraw.Draw(end)
        center('Siga para mais frases',1175,ImageFont.truetype(S,46),(255,245,238))
        center(j['handle'],1260,small,c)
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp);im.save(p/'frame.png');args=['-i',str(p/'frame.png')]
        if end is not None: end.save(p/'end.png');args+=['-i',str(p/'end.png')]
        if mode=='own':
            download(j['audio_url'],p/'audio');ff(['-ss',str(start),'-i',str(p/'audio'),'-map','0:a:0','-t',str(duration),'-vn','-ar','48000','-ac','2',str(p/'clip.wav')])
            with wave.open(str(p/'clip.wav')) as wav:
                if wav.getnframes()/wav.getframerate()<duration-.12: raise ValueError('Trecho de áudio incompleto')
            args+=['-i',str(p/'clip.wav')]
        else:args+=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
        vf=f"zoompan=z='1.015+0.015*on/{duration*30}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={duration*30}:s=1080x1920:fps=30,fade=t=out:st={duration-.6}:d=0.6"
        if end is not None:
            main_frames=duration*30-75
            zoom=f"zoompan=z='1.015+0.015*on/{main_frames}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={main_frames}:s=1080x1920:fps=30"
            filters=f"[0:v]{zoom},setsar=1[v0];[1:v]zoompan=z=1:d=75:s=1080x1920:fps=30,setsar=1,fade=t=out:st=2.1:d=0.4[v1];[v0][v1]concat=n=2:v=1:a=0[v]"
            mapping=['-filter_complex_threads','1','-filter_complex',filters,'-map','[v]','-map','2:a:0']
        else: mapping=['-map','0:v:0','-map','1:a:0','-vf',vf]
        ff(args+mapping+['-t',str(duration),'-c:v','libx264','-preset','veryfast','-crf','22','-pix_fmt','yuv420p','-threads','2','-c:a','aac','-b:a','160k','-movflags','+faststart',str(out)])
    print('MP4 criado; modo:',mode)
if __name__=='__main__':
    j=json.loads(Path(sys.argv[1]).read_text() if len(sys.argv)>1 else os.environ['AMR_JOB']);out=Path('output');out.mkdir(exist_ok=True);render(j,out/'reel.mp4');(out/'manifest.json').write_text(json.dumps({k:v for k,v in j.items() if k not in ('audio_url','logo_b64','background_url')},ensure_ascii=False,indent=2))
