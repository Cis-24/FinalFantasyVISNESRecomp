import sys
from route_env import ROUTES
r13=open(ROUTES + 'r13_battle_commands2.txt').read().splitlines()
i=next(k for k,l in enumerate(r13) if l.startswith('until 0019 == 09'))
j=next(k for k,l in enumerate(r13) if l=='until 106A == 21 60')
L=r13[i:j+1]
A=L.append
A("# Party: HP/MP 999. Terra: Fight, Magic. Wedge and Vicks: Fight. Terra also knows Osmose ($29 in her spell list).")
for l in ("poke 1609 E703E703E703E703","poke 1614 000000020101","poke 161E 00","poke 180F E703E703E703E703",
          "poke 181A 000000010101","poke 1834 E703E703E703E703","poke 183F 000000010101","poke 1A97 FF"):
    A(l)
k=[0]
def fight(last=False):
    k[0]+=1; n=k[0]
    A("press a 2"); A("until 7BC2 == 38 300"); A("poke 00BE %X9" % (n % 16)); A("press a 2")
    if last: A("until 628D == 01 3000")
    else:
        A("until 7BCB == 00 3000"); A("until 7BC2 == 05 3000"); A("poke 00BE %X1" % (n % 16))
def osmose():
    k[0]+=1; n=k[0]
    A("press down 2"); A("until 890F == 01 60"); A("press a 2"); A("until 7BC2 == 0E 300")
    for _ in range(4): A("press down 2"); A("wait 20")
    A("wait 20"); A("press a 2"); A("until 7BC2 == 38 300"); A("poke 00BE %X9" % (n % 16)); A("press a 2")
    A("until 7BCB == 00 3000"); A("until 7BC2 == 05 3000"); A("poke 00BE %X1" % (n % 16))
def start(t,hp,tag):
    A("# Battle %s: forced battle type %d"%(tag,t))
    for l in ("poke 1FF7 4D013F96FE","poke 05F4 F71F7E","poke 0594 0000CA","poke 05C7 01","poke 00E5 F71F7E0300",
              "until 8233 == 3F 300","forcepoke 201F 0%d"%t,"poke 021B 00030A00","until 7BCB == 00 3000","until 7BC2 == 05 3000","poke 00BE EE",
              "poke 3C00 "+hp,"poke 3C28 "+hp,"forcepoke 3224 00000000","dump %s_start"%tag):
        A(l)
def finish(tag):
    A("dump %s_victory"%tag)
    for m in (1,2,3):
        A("until E9F5 != 00 600"); A("wait 8"); A("dump %s_msg%d"%(tag,m)); A("press a 2"); A("until E9F5 == 00 600")
    # r13 waits for a message that stays; keep the same sequence as r13 below
for t,tag in ((1,"back"),(2,"pincer"),(3,"side")):
    start(t,"88138813" if t==1 else "01000100",tag)
    if t==1:
        osmose(); A("dump back_osmose")
        A("poke 3C00 01000100"); A("poke 3C28 01000100")
        fight(); fight(last=True)
    else:
        fight(); fight(last=True)
    A("dump %s_victory"%tag)
    for m in range(1, {1:3,2:1,3:3}[t]+1):
        A("until E9F5 != 00 600"); A("wait 8"); A("dump %s_msg%d"%(tag,m)); A("press a 2"); A("until E9F5 == 00 600")
    A("until16 1501 == 0182 1200"); A("until 0082 == 13 3000"); A("until16 00E5 == 0000 600"); A("until 00E7 == CA 100"); A("wait 60")
    A("until 106A == 21 60")
    A("dump %s_after"%tag)
A("quit")
open(sys.argv[1],'w').write('\n'.join(L)+'\n')
