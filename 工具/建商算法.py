# 用建商重建的角度，算一塊地蓋好後地主能分回多少。
# 官方：臺北市都更處「建築物工程造價要項」113年2月（鋼筋混凝土、第三級建材，元/平方公尺）；
#       臺北市「都市更新事業及權利變換計畫內有關費用提列總表」113年10月（利息、管理費、銷售費、風險費的算法）。
# 假設（官方沒有固定值）：SALE、GFA、CAR、SOFT、RATE、INDEX、TAX
P=3.305785
RC=[(5,42900),(10,55000),(15,61700),(20,67800),(99,73600)]
INDEX=1.073   # 物價調整：造價要項的範例，113年6月（漲9.8%，扣2.5%）
SALE=1.5      # 1坪容積大約登記成1.5坪可賣的房子（不含車位）
GFA=1.9       # 1坪容積大約要蓋1.9坪（含梯廳、機房、陽台、地下室）
CAR=45        # 每45坪可賣的房子配1個車位
SOFT=.14      # 設計、規劃、估價、拆遷補償、租屋安置，約為營建費的14%
RATE=.026     # 貸款年利率：三成自有資金、七成融資的混合
TAX=.025      # 印花稅、營業稅，約為前面費用的2.5%
COVER={'R1':.30,'R2':.35,'R3':.45,'R4':.50,'B1':.55,'B2':.65,'B3':.65,'B4':.75,'RN':.50,'BN':.70}
def rebuild(land,far,bonus,price,car,code):
    '''land 土地坪, far 容積率%, bonus 獎勵倍數, price 新屋萬/坪, car 車位萬/個 → dict(萬)'''
    cap=land*far/100*bonus;sale=cap*SALE;cars=sale/CAR;total=sale*price+cars*car
    fl=max(3,round(far/100*bonus/COVER.get(code[:2],.5)*1.25));unit=next(u for n,u in RC if fl<=n)*INDEX*P/1e4
    build=cap*GFA*unit;base=build*(1+SOFT);mon=6+fl*1.2+(2 if fl<=6 else 3 if fl<=15 else 4)*2.5+6
    it=base*RATE*mon/12*.5;tax=(base+it)*TAX;mg=base*.05;risk=(base+it+tax*.3+mg)*min(.16,.12*(1+max(0,mon-36)*.02));x=base+it+tax+mg+risk
    sell=x*.06;cost=x+sell
    return dict(total=total,cost=cost,back=total-cost,share=cost/total if total else 1,floors=fl,unit=unit,sale=sale)
if __name__=='__main__':
    print('和臺北市審議會真實案子比（共同負擔比＝成本和建商利潤占多少）')
    for n,f,c,p,real in(('第681次，住宅每坪153萬',560,'B3',153,'30.7%'),('第682次，每坪76萬',225,'R3',76,'最多41.4%'),('第681次，每坪63萬',225,'R3',62.7,'48.1%')):
        r=rebuild(100,f,1.5,p,300,c);print(n,'算出',f"{r['share']:.1%}",'真的',real,'樓高',r['floors'],'造價萬/坪',round(r['unit'],1))
