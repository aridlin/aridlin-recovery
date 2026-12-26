"""Portable display preferences. Only validated data crosses the USB boundary."""
import json
import re
import subprocess as sp

SCALES=(100,125,150,175,200,250,300)
OUTPUT=re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,62}')


def validate(value):
    def require(ok):
        if not ok:raise ValueError('Invalid display settings.')
    require(isinstance(value,dict) and set(value)=={'version','still','vertical','main','screens'})
    require(type(value['version']) is int and value['version']==1)
    require(type(value['still']) is bool and type(value['vertical']) is bool)
    screens=value['screens']
    require(isinstance(screens,list) and 1<=len(screens)<=12)
    names=set()
    for item in screens:
        require(isinstance(item,dict) and set(item)=={'name','width','height','scale'})
        name=item['name']
        require(isinstance(name,str) and OUTPUT.fullmatch(name) and name not in names)
        names.add(name)
        for key in ('width','height'):
            require(type(item[key]) is int and 200<=item[key]<=16384)
        require(type(item['scale']) is int and item['scale'] in scales(item))
    require(isinstance(value['main'],str) and value['main'] in names)
    return value


def scales(screen):
    w,h=screen['width']*100,screen['height']*100
    return [s for s in SCALES if s==100 or
            (w%s==h%s==0 and w//s>=720 and h//s>=520)]


def decode(raw):
    if len(raw)>4096:raise ValueError('Settings too large.')
    return validate(json.loads(raw))


def encode(value):
    return json.dumps(validate(value),separators=(',',':')).encode()


def compatible(config,outputs):
    return sorted((s['name'],s['width'],s['height']) for s in config['screens'])==sorted(
        (s['name'],s['width'],s['height']) for s in outputs)


def run(*args):
    return sp.check_output(args,timeout=5,stderr=sp.STDOUT,text=True,errors='replace')


def detect(wayland):
    screens=[]
    if wayland:
        for m in json.loads(run('hyprctl','-j','monitors')):
            if m.get('disabled'):continue
            w,h=m['width'],m['height']
            if m.get('transform',0)%2:w,h=h,w
            screens.append(dict(name=m['name'],width=w,height=h,scale=round(m['scale']*100),
                                x=m['x'],y=m['y'],active=m['focused']))
    else:
        text=run('xrandr','--query')
        for name,primary,w,h,x,y in re.findall(
                r'^(\S+) connected (primary )?(\d+)x(\d+)\+(-?\d+)\+(-?\d+)',text,re.M):
            screens.append(dict(name=name,width=int(w),height=int(h),scale=100,
                                x=int(x),y=int(y),active=bool(primary)))
    if not screens:raise ValueError('No active displays.')
    return screens


def current(screens,still):
    vertical=len({s['y'] for s in screens})>len({s['x'] for s in screens})
    order=sorted(screens,key=lambda s:s['y'] if vertical else s['x'])
    main=next((s['name'] for s in screens if s['active']),order[0]['name'])
    items=[]
    for s in order:
        item={key:s[key] for key in ('name','width','height','scale')}
        if item['scale'] not in scales(item):item['scale']=100
        items.append(item)
    return validate(dict(version=1,vertical=vertical,still=still,main=main,screens=items))


def positions(config):
    validate(config)
    x=y=0
    for s in config['screens']:
        yield s,x,y
        if config['vertical']:y+=s['height']*100//s['scale']
        else:x+=s['width']*100//s['scale']


def commands(config,wayland):
    # No configuration text or commands are read from the USB.
    commands=[]
    args=['xrandr']
    for screen,x,y in positions(config):
        name=screen['name']
        if wayland:
            commands.append('hl.monitor({output="%s",mode="preferred",position="%dx%d",scale=%g})'
                            %(name,x,y,screen['scale']/100))
        else:
            if screen['scale']!=100:raise ValueError('Scaling requires the Wayland session.')
            args.extend(['--output',name,'--pos',f'{x}x{y}'])
            if name==config['main']:args.append('--primary')
    return ['hyprctl','eval',';'.join(commands)] if wayland else args


def apply(config,wayland):
    if not compatible(config,detect(wayland)):
        raise ValueError('Connected displays changed. Rescan before applying.')
    run(*commands(config,wayland))


def matches(config,outputs):
    actual={s['name']:(s['x'],s['y'],s['scale']) for s in outputs}
    return compatible(config,outputs) and all(actual[s['name']]==(x,y,s['scale']) for s,x,y in positions(config))
