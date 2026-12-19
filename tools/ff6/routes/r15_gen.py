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


BATTLES=[(0x01,"guards",["3C00","3C02"],"3C28"),(0x0F,"tekarmor",["3C04"],"3C2C")]
NM={"guards":3,"tekarmor":1}
NF=8
for g,tag,hpaddrs,maxaddr in BATTLES:
    A("# Battle %s: event battle group $%02X, the monsters act"%(tag,g))
    for l in ("poke 1FF7 4D%02X3F96FE"%g,"poke 05F4 F71F7E","poke 0594 0000CA","poke 05C7 01","poke 00E5 F71F7E0300",
              "until 8233 == 3F 300","forcepoke 201F 00","poke 021B 00030A00","until 7BCB == 00 3000","until 7BC2 == 05 3000","poke 00BE EE"):
        A(l)
    for a in hpaddrs: A("poke %s 88138813"%a)
    A("poke %s 88138813"%maxaddr)
    if tag=="guards": A("poke 3C2A 8813")
    A("dump %s_start"%tag)
    for _ in range(NF): fight()
    A("dump %s_mid"%tag)
    for a in hpaddrs: A("poke %s 0100"%a)
    fight(last=True)
    A("dump %s_victory"%tag)
    for m in range(1,NM[tag]+1):
        A("until E9F5 != 00 600"); A("wait 8"); A("dump %s_msg%d"%(tag,m)); A("press a 2")
        if not (tag=="tekarmor" and m==NM[tag]): A("until E9F5 == 00 600")
    A("until16 1501 == 0182 1200"); A("until 0082 == 13 3000"); A("until16 00E5 == 0000 600"); A("until 00E7 == CA 100"); A("wait 60")
    A("until 106A == 21 60"); A("dump %s_after"%tag)
A("quit")
open(sys.argv[1],'w').write(chr(10).join(L)+chr(10))
