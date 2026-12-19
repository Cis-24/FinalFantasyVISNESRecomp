import sys
from route_env import ROUTES, formation
base=open(ROUTES + 'r14_battle_types.txt').read().split('\n')
prefix=base[9:37]
# (battle, group, K1 mash cycles with monsters alive, K2 mash cycles to finish)
ALL=[(387,0x7D,0,30,30,'fight'),(452,0x52,0,30,6,'dead'),(444,0x75,0,30,6,'dead'),(462,0x5C,10,30,6,'dead'),(440,0x47,0,30,6,'dead'),(473,0x67,0,30,6,'dead'),(460,0x5A,0,30,6,'dead')]
sel=[int(x) for x in sys.argv[2].split(',')]
SEL=sel
out=prefix+['poke 1609 E703E703E703E703','poke 1614 000000020101','poke 161E 00','poke 180F E703E703E703E703','poke 181A 000000010101','poke 1834 E703E703E703E703','poke 183F 000000010101','poke 1A97 FF']
for (b,g,K0,K1,K2,mode) in [a for a in ALL if a[0] in sel]:
    slots=[i for i,m in enumerate(formation(b)[1]) if m!=0x1ff]
    out+=['# Battle %d: event battle group $%02X'%(b,g),'wait 30']+([] if (K0 or b==SEL[0]) else ['forcepoke 3218 FFFFFFFFFFFFFFFF'])+['poke 1609 E703E703E703E703','poke 180F E703E703E703E703','poke 1834 E703E703E703E703',
     "poke 1FF7 4D%02X3F96FE"%g,"poke 05F4 F71F7E","poke 0594 0000CA","poke 05C7 01","poke 00E5 F71F7E0300",
     "until 8233 == 3F 300","forcepoke 201F 00"]+(["forcepoke 3218 0000000000000000"] if K0 else [])+["poke 021B 00030A00","until 7BCB == 00 3000"]+([] if K0 else ["until 7BC2 == 05 3000","forcepoke 3218 0000000000000000"])
    out+=['poke %X 88138813'%(0x3BFC+2*s) for s in slots]+['poke %X 88138813'%(0x3C24+2*s) for s in slots]+['poke 3C1C 0F270F270F27','dump b%d_start'%b]
    for k in range(K0): out+=['poke 3BF4 0F270F270F27','press a 2','wait 58']
    for k in range(K1): out+=['poke 3BF4 0F270F270F27','poke 3EE4 0000000000000000','press a 2','wait 58']
    out+=['dump b%d_mid'%b]+(['poke %X 8000'%(0x3EE4+2*(4+s)) for s in slots] if mode=='dead' else ['poke %X 0100'%(0x3BFC+2*s) for s in slots]+['forcepoke 3218 FFFFFFFFFFFFFFFF'])
    for k in range(K2): out+=['poke 3BF4 0F270F270F27','press a 2','wait 58']
    out+=['press a 2','wait 58']*10+['dump b%d_pre'%b,'until 628D == 01 6000','dump b%d_victory'%b]
    out+=['press a 2','wait 40']*12
    out+=['until16 1501 == 0182 1200','until 0082 == 13 3000','until16 00E5 == 0000 600','until 00E7 == CA 100','wait 60','until 106A == 21 900','dump b%d_after'%b]
out+=['quit']
open(sys.argv[1],'w').write('\n'.join(out)+'\n')
