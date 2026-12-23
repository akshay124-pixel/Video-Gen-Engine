"""Reference profiles are editorial interpretations of measured features."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parent
directory=ROOT/'reference_analysis'
def profile(name,stats,accent='#38EA92',layout='circle',marker='block',size=27,y=71,face='right'):
    return dict(name=name,version=1,accent=accent,font='Arial Black',captionSize=84,position=y,
        faceSize=size,anchor=face,layout=layout,marker=marker,canvas=stats['background'],
        rhythm=stats['meanShot'],loudness=max(-22,min(-14,round(stats['audio'].get('i',-16)))),
        interval=max(4,round(stats['meanShot']*2)),entry=140,zoom=.035,animation='pop',
        caption='active',reference=name,motion='auto',transition='soft',pause=.85,hook=True,
        brand='',outro='',background='ink')
def profiles():
    return json.loads((directory/'style_profiles.json').read_text(encoding='utf8'))['profiles']
if __name__=='__main__':
    measured=json.loads((directory/'scene_breakdowns.json').read_text())
    a,b,c=measured.values()
    agents=profile('AgentsRoom',a,'#40F98B','circle','ink',30,74)
    mole=profile('Mole',b,'#20E191','stack','block',27,66)
    hq=profile('StartNowHQ',c,'#8179ED','circle','violet',25,73,'lower')
    blend=profile('Studio DNA',dict(background='#0D1218',meanShot=round(sum(x['meanShot'] for x in (a,b,c))/3,2),audio={'i':-14}))
    blend['layout']='auto'
    motion=json.loads((directory/'motion_patterns.json').read_text())
    from statistics import median
    for key,prof in zip(measured,[agents,mole,hq]):
        circles=[c for row in motion.get('flow',{}).get(key,[]) for c in row[5]]
        if circles:
            prof['faceSize']=min(36,max(16,round(100*median(x[2] for x in circles))))
            prof['anchor']='lower' if median(x[1] for x in circles)>.55 else 'right'
            prof['centerY']=min(.78,max(.13,median(x[1] for x in circles)))
    (directory/'style_profiles.json').write_text(json.dumps(dict(schema=1,profiles=[blend,agents,mole,hq],sources=measured),indent=2))
