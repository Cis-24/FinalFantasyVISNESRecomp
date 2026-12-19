import sys
from route_env import ROUTES, formation
base=open(ROUTES + 'r14_battle_types.txt').read().split('\n')
prefix=base[9:37]
B=[(235,0x98,4,'',-1),(64,0x0b,4,'',1),(17,0x05,4,'',1),(38,0x07,4,'',4),(158,0x1f,4,'',4)]
if len(sys.argv)>2: B=[b for b in B if str(b[0]) in sys.argv[2].split(',')]
out=prefix+['# Party: HP/MP 999. Terra: Fight, Magic. Wedge and Vicks: Fight.','poke 1609 E703E703E703E703','poke 1614 000000020101','poke 161E 00','poke 180F E703E703E703E703','poke 181A 000000010101','poke 1834 E703E703E703E703','poke 183F 000000010101','poke 1A97 FF']
for (b,g,NF,_,nm) in B:
    slots=[i for i,m in enumerate(formation(b)[1]) if m!=0x1ff]
    out+=['# Battle %d: event battle group $%02X'%(b,g),'wait 30','poke 1608 03','poke 1611 600000','poke 180E 01','poke 1817 000000','poke 1833 01','poke 183C 000000','poke 1609 E703E703E703E703','poke 180F E703E703E703E703','poke 1834 E703E703E703E703',"poke 1FF7 4D%02X3F96FE"%g,"poke 05F4 F71F7E","poke 0594 0000CA","poke 05C7 01","poke 00E5 F71F7E0300",
     "until 8233 == 3F 300","forcepoke 201F 00","poke 021B 00030A00","until 7BCB == 00 3000","until 7BC2 == 05 3000","poke 00BE EE"]
    out+=['poke %X 88138813'%(0x3BFC+2*s) for s in slots]+['poke %X 88138813'%(0x3C24+2*s) for s in slots]+['poke 3C1C 0F270F270F27','dump b%d_start'%b]
    for n in range(1,NF+1):
        out+=['poke 3BF4 0F270F270F27','press a 2','until 7BC2 == 38 300','poke 00BE %X9'%n,'press a 2','until 7BCB == 00 3000','until 7BC2 == 05 3000','poke 00BE %X1'%n]
    out+=['dump b%d_mid'%b]+['poke %X 0100'%(0x3BFC+2*s) for s in slots]
    for k in range(len(slots)):
        n=NF+1+k
        out+=['poke 3BF4 0F270F270F27','press a 2','until 7BC2 == 38 300','poke 00BE %X9'%(n%16),'press a 2']
        if k<len(slots)-1: out+=['until 7BCB == 00 3000','until 7BC2 == 05 3000','poke 00BE %X1'%(n%16)]
        else: out+=['until 628D == 01 3000']
    out+=['dump b%d_victory'%b]
    for m in range(1,max(nm,0)+1):
        out+=['until E9F5 != 00 600','wait 8','dump b%d_msg%d'%(b,m),'press a 2']
        if m<nm: out+=['until E9F5 == 00 600']
    out+=['until16 1501 == 0182 1200','until 0082 == 13 3000','until16 00E5 == 0000 600','until 00E7 == CA 100','wait 60','until 106A == 21 60','dump b%d_after'%b]
out+=['quit']
open(sys.argv[1],'w').write('\n'.join(out)+'\n')
