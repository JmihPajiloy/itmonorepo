"""Проверка фактических выводов GNS3, маршрутизации 802.1Q и обменов DHCP."""
import argparse
import json
from pathlib import Path
import subprocess
import shutil
import topology
from experiment import REPLY
from verify import frames, ROUTED_REQUESTS, require


def verify(root):
    recorded=json.loads((root/'results.json').read_text())['checks']
    require(len(recorded)==31 and all(c['passed'] for c in recorded), 'Ожидалась 31 успешная проверка стенда')
    pings={}
    for key in ('l2-pc1-pc2','l2-pc1-pc3','l2-pc1-pc4'):
        count=len(REPLY.findall((root/f'{key}.txt').read_text()))
        require(count == (3 if key.endswith('pc2') else 0),key)
        pings[key]=count
    for prefix in ('routed','dhcp-ping'):
        for src in topology.PCS:
            for dst in topology.PCS:
                if src==dst: continue
                key=f'{prefix}-{src}-{dst}'.lower()
                count=len(REPLY.findall((root/f'{key}.txt').read_text()))
                require(count==3,key); pings[key]=count
    nodes=json.loads((root/'nodes.json').read_text())
    for sw in topology.SWITCHES:
        node=next(n for n in nodes if n['name']==sw)
        mapping={p['port_number']:p for p in node['properties']['ports_mapping']}
        for port in range(4):
            peer=topology.peer(sw,port)
            if not peer: continue
            client=peer[0] in topology.PCS
            require(mapping[port]['type']==('access' if client else 'dot1q'),f'{sw} порт {port}')
            require(mapping[port]['vlan']==(topology.PC_VLAN[peer[0]] if client else 1),f'{sw} VLAN порта {port}')
    leases=json.loads((root/'leases.json').read_text())
    require(len({v['address'] for v in leases.values()})==4,'Четыре разных адреса DHCP')
    for pc,v in leases.items():
        vlan=topology.PC_VLAN[pc]
        require(v['address'].startswith(f'10.{vlan}.0.') and 10<=int(v['address'].split('.')[-1])<=100 and v['gateway']==topology.gateway(vlan),f'Аренда {pc}')
        require(v['address'] in (root/'dhcp.leases').read_text(),f'Аренда {pc} на сервере')
        info=(root/f'ip-{pc.lower()}.txt').read_text()
        require(f"{v['address']}/16" in info and v['gateway'] in info,f'Адрес и маска {pc}')
    tshark=shutil.which('tshark') or '/Applications/Wireshark.app/Contents/MacOS/tshark'
    trunk=frames(tshark,root/'captures/trunk-r1-iou1.pcap')
    access=frames(tshark,root/'captures/access-iou3-pc4.pcap')
    require(all(not f['vlan.id'] for f in access),'Кадры порта доступа не должны иметь теги')
    require(any(f['icmp.type']=='8' for f in access),'В захвате порта доступа должны быть Echo Request')
    pairs={}
    for src,dst in ROUTED_REQUESTS:
        incoming={}; samples=[]
        for f in trunk:
            if (f['ip.src'],f['ip.dst'],f['icmp.type'])!=(topology.static(src),topology.static(dst),'8'):continue
            key=f['icmp.ident'],f['icmp.seq']
            if f['vlan.id']==str(topology.PC_VLAN[src]):incoming[key]=f
            elif f['vlan.id']==str(topology.PC_VLAN[dst]) and key in incoming:
                original=incoming.pop(key)
                require(int(original['ip.ttl'])==int(f['ip.ttl'])+1,'TTL после R1')
                samples.append({'frames':[int(original['frame.number']),int(f['frame.number'])],'ttl':[int(original['ip.ttl']),int(f['ip.ttl'])]})
        require(len(samples)>=3,f'Три пары Echo Request {src} → {dst}')
        pairs[f'{src}->{dst}']={'samples':samples}
    fields=['vlan.id','dhcp.id','dhcp.hw.mac_addr','dhcp.option.dhcp','dhcp.ip.your']
    cmd=[tshark,'-n','-r',str(root/'captures/trunk-r1-iou1.pcap'),'-Y','dhcp','-T','fields','-E','occurrence=f']
    for field in fields:cmd+=['-e',field]
    exchanges={}
    for row in subprocess.check_output(cmd,text=True).splitlines():
        vlan,xid,mac,kind,address=(row+'\t'*5).split('\t')[:5]
        entry=exchanges.setdefault((vlan,xid,mac),{'types':set(),'addresses':set()})
        entry['types'].add(kind)
        if address in {v['address'] for v in leases.values()}:entry['addresses'].add(address)
    complete=[{'vlan':int(k[0]),'transaction':k[1],'mac':k[2],'addresses':sorted(v['addresses'])} for k,v in exchanges.items() if {'1','2','3','5'}<=v['types']]
    require({a for e in complete for a in e['addresses']}=={v['address'] for v in leases.values()},'Полный DORA для каждого клиента')
    return {'pings':pings,'router':{'leases':leases},'captures':{'trunk_tags':sorted({int(f['vlan.id']) for f in trunk if f['vlan.id']}),'trunk_pairs':pairs,'dhcp_dora':complete,'trunk_frames':len(trunk),'access_frames':len(access)}}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=Path);p.add_argument('--write',action='store_true');args=p.parse_args()
    result=verify(args.root);target=args.root/'summary.json'
    if args.write:target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    else:require(json.loads(target.read_text())==result,'Итоги расходятся с сохранёнными данными')
    print(f"Подтверждены 27 проб ping, 4 аренды DHCP с DORA, VLAN 90/100/110, уменьшение TTL на R1 и отсутствие тегов на порту доступа.")
