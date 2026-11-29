import base64,io,math,random,subprocess,tempfile,wave
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageChops
FAMILIES=('sunset','rain','road','bokeh','stars')
STOCK=(
    'https://upload.wikimedia.org/wikipedia/commons/2/27/Golden_sunset_filmed_in_January.webm',
    'https://upload.wikimedia.org/wikipedia/commons/9/95/Raindrops_against_the_window_in_the_night_city%2C_Las_Palmas.webm',
    'https://upload.wikimedia.org/wikipedia/commons/e/ee/Sunrise_Glow_Over_Surf_Beach_with_Pink_Horizon_and_Vibrant_Sand_Tones.webm',
    'https://upload.wikimedia.org/wikipedia/commons/e/eb/Cows_feeding_on_hay.webm',
) # CC0. Source pages and authors listed in WordPress.


def backdrop(kind,variant,path):
    w,h=360,640; rng=random.Random(125+variant*37+FAMILIES.index(kind)*231)
    palettes={'sunset':((27,23,51),(182,91,43),(255,184,95)), 'rain':((8,19,37),(33,62,83),(154,204,233)), 'road':((26,27,48),(158,91,49),(244,174,94)), 'bokeh':((24,10,30),(65,22,42),(237,158,119)), 'stars':((8,13,36),(30,39,77),(165,190,251))}
    a,b,c=palettes[kind]; base=Image.new('RGB',(w,h)); d=ImageDraw.Draw(base)
    for y in range(h):
        v=math.sin(y/h*math.pi*.85);d.line((0,y,w,y),fill=tuple(int(a[k]*(1-v)+b[k]*v) for k in range(3)))
    if kind in ('sunset','road'):
        glow=Image.new('RGB',(w,h));g=ImageDraw.Draw(glow);x=94+variant*42;g.ellipse((x-48,230,x+48,326),fill=c);base=ImageChops.add(base,glow.filter(ImageFilter.GaussianBlur(25)),scale=1.2);d=ImageDraw.Draw(base);d.ellipse((x-24,254,x+24,302),fill=c)
        for k in range(4):
            points=[(i,int(335+k*44+16*math.sin(i/65+k+variant)+9*math.sin(i/22+k))) for i in range(-10,w+11,10)];d.polygon(points+[(w,h),(0,h)],fill=(max(8,43-k*9),max(10,38-k*6),max(15,50-k*8)))
        if kind=='road':d.polygon([(174,369),(187,369),(325,h),(38,h)],fill=(49,42,48));d.line((180,381,181,640),fill=(129,106,79),width=2)
    elif kind in ('bokeh','rain'):
        gl=Image.new('RGB',(w,h));g=ImageDraw.Draw(gl)
        for _ in range(18):
            x,y,r=rng.randrange(w),rng.randrange(h),rng.randrange(8,44);g.ellipse((x-r,y-r,x+r,y+r),fill=tuple(int(v*.45) for v in c))
        base=ImageChops.add(base,gl.filter(ImageFilter.GaussianBlur(12)))
    particles=[(rng.random()*w,rng.random()*h,rng.uniform(1,4),rng.random()*6.28) for _ in range(75)]
    cmd=['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-r','15','-i','-','-an','-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-threads','2',str(path)]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        for frame in range(120):
            t=frame/120;im=base.copy();d=ImageDraw.Draw(im,'RGBA')
            for x,y,r,phase in particles:
                xx=(x+14*math.sin(t*2*math.pi+phase))%w;yy=(y-t*h*(kind=='rain')+22*math.sin(t*2*math.pi+phase))%h;alpha=int(35+85*(.5+.5*math.sin(t*2*math.pi+phase)))
                if kind=='rain':d.line((xx,yy,xx-5,yy+22+r*3),fill=(*c,alpha),width=1)
                else:d.ellipse((xx-r,yy-r,xx+r,yy+r),fill=(*c,alpha))
            proc.stdin.write(im.tobytes())
        proc.stdin.close()
        if proc.wait(timeout=60):raise RuntimeError('Falha no fundo animado')
    finally:
        if proc.poll() is None:proc.kill();proc.wait()

def render_cinematic(j,out):
    from render import W,H,P,F,S,ff,download,wrap
    duration=j['duration'];mode=j['mode'];kind=j['background'];variant=j.get('background_variant',0)
    if kind not in (*FAMILIES,'custom','premium') or type(variant)!=int or not 0<=variant<4:raise ValueError('Fundo inválido')
    accent=(*P[j['theme']][2],255);white=(255,248,237,255);pos=j.get('logo_position','none');logo=None
    if pos not in ('none','top','corner','end'):raise ValueError('Posição inválida')
    if pos!='none':
        encoded=j.get('logo_b64','')
        if not isinstance(encoded,str) or len(encoded)>56000:raise ValueError('Logo inválida')
        with Image.open(io.BytesIO(base64.b64decode(encoded,validate=True))) as src:
            if src.format!='WEBP' or max(src.size)>600:raise ValueError('Formato da logo inválido')
            logo=src.convert('RGBA')
    def place(im,size,x,y):
        asset=logo.resize((size,round(size*logo.height/logo.width)),Image.Resampling.LANCZOS);im.alpha_composite(asset,(x-asset.width//2,y-asset.height//2))
    def center(d,s,y,f,col):
        while d.textlength(s,font=f)>790 and len(s)>1:s=s[:-2]+'…'
        d.text((W//2,y),s,font=f,fill=col,anchor='mm',stroke_width=2,stroke_fill=(8,6,12,210))
    small=ImageFont.truetype(S,33);sub=ImageFont.truetype(S,28)
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp);bg=p/'background.mp4';fmt='mov'
        if kind=='premium':
            bg=p/'background.webm';fmt='matroska'
            print('Cinematic Premium — source:',STOCK[variant],flush=True)
            try:download(STOCK[variant],bg)
            except Exception as exc:raise RuntimeError('Fonte CC0 indisponível; escolha outro fundo.') from exc
        elif kind=='custom':download(j['background_url'],bg)
        else:backdrop(kind,variant,bg)
        probe=subprocess.run(['ffprobe','-v','error','-protocol_whitelist','file','-f',fmt,'-select_streams','v:0','-show_entries','stream=width,height','-of','csv=p=0',str(bg)],capture_output=True,text=True,check=True,timeout=20).stdout.strip().split(',')
        if len(probe)!=2 or not all(v.isdigit() and 1<=int(v)<=4096 for v in probe):raise ValueError('Vídeo de fundo inválido ou acima de 4096 px')
        layer=Image.new('RGBA',(W,H))
        # Soft local contrast instead of obscuring the entire image.
        shade=Image.new('L',(W,H));sd=ImageDraw.Draw(shade)
        sd.rounded_rectangle((90,640,990,1280),radius=65,fill=155)
        shade=shade.filter(ImageFilter.GaussianBlur(65));veil=Image.new('RGBA',(W,H),(8,6,12,0));veil.putalpha(shade);layer.alpha_composite(veil)
        d=ImageDraw.Draw(layer)
        d.rounded_rectangle((125,675,955,1245),radius=40,outline=(*accent[:3],55),width=2)
        if logo and pos=='top':place(layer,270,540,345)
        elif logo and pos=='corner':place(layer,175,210,310);center(d,j['profile'],430,small,accent)
        else:center(d,j['profile'],345,small,accent)
        center(d,j['category'].upper(),555,sub,accent);d.line((455,605,625,605),fill=accent,width=3);center(d,'“',697,ImageFont.truetype(F,85),accent)
        if j['song']:
            for i,row in enumerate(wrap(d,j['song'],sub,750)[:3]):center(d,row,1400+i*37,sub,white)
        center(d,j['handle'],1570,small,accent);layer.save(p/'main.png')
        for size in range(72,29,-3):
            f=ImageFont.truetype(F,size)
            try:rows=wrap(d,j['phrase'],f,730)
            except ValueError:continue
            step=int(size*1.32)
            if len(rows)*step<=450:break
        else:raise ValueError('Frase longa demais para o layout')
        end_at=duration-2.5 if logo else duration
        args=['-stream_loop','-1','-protocol_whitelist','file','-f',fmt,'-i',str(bg),'-i',str(p/'main.png')]
        filters=["[0:v]fps=30,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,eq=brightness=-0.035:contrast=1.04:saturation=1.08,format=yuv420p[bg]",f"[bg][1:v]overlay=enable='lt(t,{end_at})'[v1]"]
        prev='v1';y=int(970-(len(rows)-1)*step/2);n=2
        for i,row in enumerate(rows):
            line=Image.new('RGBA',(800,step+20));ld=ImageDraw.Draw(line);ld.text((400,(step+20)//2),row,font=f,anchor='mm',fill=accent if i==len(rows)-1 else white,stroke_width=2,stroke_fill=(8,6,12,255));line.save(p/f'line{i}.png');args+=['-i',str(p/f'line{i}.png')];when=i*min(.65,3/max(1,len(rows)));label=f'v{n}';filters.append(f"[{prev}][{n}:v]overlay=140:{y-(step+20)//2}:enable='between(t,{when:.3f},{end_at-.01})'[{label}]");prev=label;n+=1;y+=step
        if logo:
            end=Image.new('RGBA',(W,H),(8,5,12,120));ed=ImageDraw.Draw(end);place(end,430,540,790);ed.line((450,1080,630,1080),fill=accent,width=3);center(ed,'Siga para mais frases',1170,ImageFont.truetype(S,46),white);center(ed,j['handle'],1250,small,accent);end.save(p/'end.png');args+=['-i',str(p/'end.png')];filters.append(f"[{prev}][{n}:v]overlay=enable='gte(t,{end_at})'[outv]");prev='outv';n+=1
        if mode=='own':
            download(j['audio_url'],p/'audio');ff(['-protocol_whitelist','file','-ss',str(j['start']),'-i',str(p/'audio'),'-map','0:a:0','-t',str(duration),'-vn','-ar','48000','-ac','2',str(p/'clip.wav')])
            with wave.open(str(p/'clip.wav')) as wav:
                if wav.getnframes()/wav.getframerate()<duration-.12:raise ValueError('Trecho de áudio incompleto')
            args+=['-i',str(p/'clip.wav')]
        else:args+=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
        filters.append(f'[{prev}]fade=t=out:st={duration-.35}:d=0.35[v]')
        ff(args+['-filter_complex_threads','1','-filter_complex',';'.join(filters),'-map','[v]','-map',f'{n}:a:0','-t',str(duration),'-c:v','libx264','-preset','veryfast','-crf','23','-maxrate','6M','-bufsize','12M','-pix_fmt','yuv420p','-threads','2','-c:a','aac','-b:a','160k','-movflags','+faststart',str(out)])
