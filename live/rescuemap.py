"""Conservative, bounded rendering of GNU ddrescue's byte ranges."""
from collections import Counter

STATES = {'+':'Recovered','?':'Untried','*':'Untrimmed','/':'Unscraped','-':'Bad'}


def surface(text,total,cells=256):
    if total<=0 or cells<=0:
        raise ValueError('Missing source size.')
    cursor=0
    counts=Counter()
    grid=['+']*cells
    severity=''.join(STATES)
    header=False
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        parts=line.split()
        if not header:
            if len(parts) not in (2,3) or parts[1] not in ('?','*','/','-','+','F','G','%'):
                raise ValueError('Invalid map header.')
            header=True
            continue
        if len(parts)!=3 or parts[-1] not in STATES:
            raise ValueError('Invalid rescue map entry.')
        start,length=(int(x,0) for x in parts[:2])
        end=start+length
        if start!=cursor or length<=0 or end>total:
            raise ValueError('Map has gaps, overlaps or invalid bounds.')
        code=parts[-1]
        counts[code]+=length
        for slot in range(start*cells//total, (end*cells+total-1)//total):
            if severity.index(code)>severity.index(grid[slot]):
                grid[slot]=code
        cursor=end
    if cursor!=total:
        raise ValueError('Incomplete map coverage.')
    return dict(total=total,counts=dict(counts),grid=''.join(grid))


def blank(total):
    return surface(f'0 ? 1\n0 {total} ?',total)
