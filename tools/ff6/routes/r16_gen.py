import sys,json
from route_env import HERE
r=open(HERE + 'battle_setup.txt').read().split('\n')
i=r.index('poke 00BE EE')
PRE=r[:i+1]
# the battle start lines (from event poke) are part of PRE; split: prefix up to 'until 106A == 21 60' + party pokes, then per-battle block
j=r.index('until 106A == 21 60')
k0=r.index('poke 1FF7 4D013F96FE')
SETUP=r[:k0]          # includes party pokes and spell list, up to before the event poke
BATTLE_HEAD=r[k0:i+1] # event poke .. poke 00BE EE
cfg=json.load(open(sys.argv[1]))   # [[start,end,nmessages,tag],...]
L=list(SETUP); A=L.append
cnt=[0]
LAST_WAIT={'b2':410}   # r16 (r16_battles.json); r17 (r17_battles.json) has no b2
SPELL_WAIT={('b3',36):410}   # r17 (r17_battles.json): after spell 36 of battle 1, co-sim under the HDMA pin (12-16)
def nb(): cnt[0]+=1; return cnt[0]%16
for bi,item in enumerate(cfg):
    spells,nm,tag=item[:3]; mode=item[3] if len(item)>3 else 'spell'
    s=spells[0]; e=spells[-1]; kill=False
    if len(item) > 4: A('wait %d' % item[4])   # before the battle event (co-sim start phase, STATUS)
    for l in BATTLE_HEAD: A(l)
    for l in ("poke 3C00 FFFFFFFF","poke 3C28 FFFFFFFF","forcepoke 3224 00000000","forcepoke 321A 00000000","forcepoke 3C08 E703","forcepoke 3BF4 E703","dump %s_start"%tag): A(l)
    for idx,n in enumerate(spells):
        A("press down 2"); A("until 890F == 01 60"); A("press a 2"); A("until 7BC2 == 0E 300")
        for _ in range(n//2): A("press down 2"); A("wait 10")
        if n%2: A("press right 2"); A("wait 10")
        A("press a 2"); A("until 7BC2 == 38 300"); A("poke 00BE %X9"%nb()); A("press a 2")
        if len(sys.argv)>3 and idx==int(sys.argv[3]): A("wait 900"); A("dump dbgA"); A("wait 900"); A("dump dbgB"); A("quit"); break
        if idx==len(spells)-1 and mode=='spell':
            A("until 628D == 01 3000"); break
        if idx==len(spells)-1 and mode=='escape':
            A("until 0082 == 13 3000"); A("until 106A == 21 3000"); A("dump %s_after"%tag); break
        if idx==len(spells)-1 and mode=='berserk':
            A("poke 3C00 01000100"); A("until 628D == 01 6000"); break
        A("until 7BCB == 00 3000"); A("until 7BC2 == 05 3000"); A("poke 00BE %X1" % (cnt[0] % 16)); A("poke 3C00 FFFFFFFF")
        if idx==0:
            for _ in range(2):
                A("press a 2"); A("until 7BC2 == 38 300"); A("poke 00BE %X9"%nb()); A("press a 2"); A("until 7BCB == 00 3000"); A("until 7BC2 == 05 3000"); A("poke 00BE %X1" % (cnt[0] % 16))
        # co-sim (STATUS "Victory song split"): 410 frames before spell 27, the last of battle 2 of r16
        A("wait %d" % SPELL_WAIT.get((tag, n), LAST_WAIT.get(tag, 400) if idx == len(spells) - 2 else 400))
        if idx%9==8 or len(sys.argv)>4: A("dump %s_c%02d"%(tag,n))
    if kill:
        A("poke 3C00 01000100"); A("press a 2"); A("until 7BC2 == 38 300"); A("poke 00BE %X9"%nb()); A("press a 2"); A("until 628D == 01 3000")
    if mode=='escape': continue
    if mode=='fight2':
        A("poke 3C00 01000100")
        for q in range(2):
            A("press a 2"); A("until 7BC2 == 38 300"); A("poke 00BE %X9"%nb()); A("press a 2")
            if q==0: A("until 7BCB == 00 3000"); A("until 7BC2 == 05 3000"); A("wait 400")
        A("until 628D == 01 3000")
    A("dump %s_victory"%tag)
    for m in range(1,nm+1):
        A("until E9F5 != 00 600"); A("wait 8"); A("dump %s_msg%d"%(tag,m)); A("press a 2")
        if m<nm: A("until E9F5 == 00 600")
    for l in ("until16 1501 == 0182 1200","until 0082 == 13 3000","until16 00E5 == 0000 600","until 00E7 == CA 100","wait 60","until 106A == 21 60","dump %s_after"%tag): A(l)
A("quit")
open(sys.argv[2],'w').write(chr(10).join(L)+chr(10))
