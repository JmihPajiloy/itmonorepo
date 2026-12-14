"""Реальные опыты GNS3 с Ethernet switch, VPCS и Linux R1, без Cisco IOL."""
import argparse
import json
from pathlib import Path
import subprocess
import time

import topology
from gns3 import Controller, Console
from experiment import Evidence, REPLY, DHCP_LEASE

PROJECT_ID = '8221d403-f19b-4c50-a1fe-550c4fb40a04'
API = Controller('http://127.0.0.1:3080/v2')
BASE = f'/projects/{PROJECT_ID}'


def shell(command):
    return subprocess.check_output(['sh', '-ec', command], text=True)


def run(root):
    evidence = Evidence(root)
    project = next((p for p in API.get('/projects') if p['project_id'] == PROJECT_ID), None)
    if project:
        raise RuntimeError('Проект уже существует. Для повторного прогона используйте новый --project-id.')
    API.post('/projects', {'name': 'comp-seti-lab4-open', 'project_id': PROJECT_ID})
    shell('ip link show tap-r1 >/dev/null 2>&1 || ip tuntap add tap-r1 mode tap; ip link set tap-r1 up; sysctl -w net.ipv4.ip_forward=1')
    nodes = {}
    for name in ('R1',) + topology.SWITCHES + topology.PCS:
        props = {}
        node_type = 'vpcs'
        if name == 'R1':
            node_type = 'cloud'
            props = {'ports_mapping': [{'name': 'tap-r1', 'port_number': 0, 'type': 'tap', 'interface': 'tap-r1'}]}
        elif name in topology.SWITCHES:
            node_type = 'ethernet_switch'
            ports = []
            for number in range(4):
                peer = topology.peer(name, number)
                vlan = topology.PC_VLAN[peer[0]] if peer and peer[0] in topology.PCS else 1
                ports.append({'name': f'Et0/{number}', 'port_number': number,
                              'type': 'access' if peer and peer[0] in topology.PCS else 'dot1q', 'vlan': vlan})
            props = {'ports_mapping': ports}
        x,y = topology.POSITION[name]
        nodes[name] = API.post(BASE+'/nodes', {'name': name, 'node_type': node_type,
            'compute_id': 'local', 'x': x, 'y': y, 'properties': props,
            'symbol': ':/symbols/classic/router.svg' if name == 'R1' else
                      ':/symbols/classic/ethernet_switch.svg' if name in topology.SWITCHES else ':/symbols/classic/computer.svg'})
    links = {}
    for a,pa,b,pb,_,_ in topology.LINKS:
        links[a,b] = API.post(BASE+'/links', {'nodes': [
            {'node_id':nodes[a]['node_id'], 'adapter_number':0, 'port_number':pa},
            {'node_id':nodes[b]['node_id'], 'adapter_number':0, 'port_number':pb}]})
    for name in topology.PCS:
        API.post(BASE+f"/nodes/{nodes[name]['node_id']}/start", {})
    consoles = {}
    for name in topology.PCS:
        node = API.get(BASE+f"/nodes/{nodes[name]['node_id']}")
        c = Console('127.0.0.1', node['console'], evidence.transcript(name)); c.connect(); c.sendline(); c.wait_prompt(30)
        consoles[name] = c
        command = f'ip {topology.static(name)} {topology.NETMASK} {topology.gateway(topology.PC_VLAN[name])}'
        evidence.text(f'static-{name}', command, c.command(command))
    def ping(key, src, dest, expected=True):
        output = consoles[src].command(f'ping {dest} -c 3', timeout=35)
        evidence.text(key, f'{src}> ping {dest} -c 3', output)
        replies = len(REPLY.findall(output))
        evidence.check(key, f'{src} → {dest}', '3' if expected else '0', replies, replies == (3 if expected else 0), source=src, target=dest)
    ping('l2-pc1-pc2', 'PC1', topology.static('PC2'))
    ping('l2-pc1-pc3', 'PC1', topology.static('PC3'), False)
    ping('l2-pc1-pc4', 'PC1', topology.static('PC4'), False)
    for vlan in topology.VLANS:
        shell(f'ip link add link tap-r1 name tap-r1.{vlan} type vlan id {vlan}; ip addr add {topology.gateway(vlan)}/16 dev tap-r1.{vlan}; ip link set tap-r1.{vlan} up')
    captures = (('R1','IOU1','trunk-r1-iou1.pcap'),('IOU3','PC4','access-iou3-pc4.pcap'))
    for a,b,filename in captures:
        API.post(BASE+f"/links/{links[a,b]['link_id']}/start_capture", {'capture_file_name':filename})
    for src in topology.PCS:
        for dst in topology.PCS:
            if src != dst:
                ping(f'routed-{src}-{dst}', src, topology.static(dst))
    config = ['port=0','bind-interfaces','dhcp-authoritative','log-dhcp',f'dhcp-leasefile={root}/dhcp.leases','pid-file=/tmp/lab4-dnsmasq.pid']
    for vlan in topology.VLANS:
        config += [f'interface=tap-r1.{vlan}',f'dhcp-range=set:v{vlan},10.{vlan}.0.10,10.{vlan}.0.100,255.255.0.0,1h',
                   f'dhcp-option=tag:v{vlan},3,10.{vlan}.0.1',f'dhcp-option=tag:v{vlan},6']
    path = root/'dnsmasq.conf'; path.write_text('\n'.join(config)+'\n')
    shell(f'dnsmasq --conf-file={path} --log-facility={root}/dhcp-server.log')
    leases = {}
    for name,c in consoles.items():
        output = c.command('ip dhcp',timeout=50)
        evidence.text(f'dhcp-{name}',f'{name}> ip dhcp',output)
        evidence.text(f'ip-{name}',f'{name}> show ip',c.command('show ip'))
        match = DHCP_LEASE.search(output)
        if not match:
            raise RuntimeError(f'{name} не получил адрес: {output}')
        address,prefix,gw = match.groups(); vlan = topology.PC_VLAN[name]
        evidence.check(f'lease-{name}',f'DHCP {name}', f'VLAN {vlan}, /16', address,
            address.startswith(f'10.{vlan}.0.') and 10 <= int(address.split('.')[-1]) <= 100 and prefix == '16' and gw == topology.gateway(vlan))
        leases[name] = {'address':address,'gateway':gw,'vlan':vlan}
        c.command('save')
    for src in topology.PCS:
        for dst in topology.PCS:
            if src != dst:
                ping(f'dhcp-ping-{src}-{dst}',src,leases[dst]['address'])
    for a,b,filename in captures:
        API.post(BASE+f"/links/{links[a,b]['link_id']}/stop_capture", {})
        data=API.get(f'/compute/projects/{PROJECT_ID}/files/project-files/captures/{filename}',raw=True)
        (root/'captures'/filename).write_bytes(data)
    evidence.text('router-addresses','ip -d addr show',shell('ip -d addr show'))
    evidence.text('router-routes','ip route',shell('ip route'))
    (root/'nodes.json').write_text(json.dumps(API.get(BASE+'/nodes'),indent=2))
    (root/'leases.json').write_text(json.dumps(leases,indent=2))
    (root/'environment.json').write_text(json.dumps({'gns3':API.get('/version'),'kernel':shell('uname -a').strip(),'dnsmasq':shell('dnsmasq --version').splitlines()[0]},indent=2))
    evidence.save()
    for c in consoles.values(): c.close()
    for name in topology.PCS:
        API.post(BASE+f"/nodes/{nodes[name]['node_id']}/stop", {})
    data=API.get(BASE+'/export',raw=True,timeout=120)
    (root.parent/'generated'/'lab4.gns3project').write_bytes(data)
    print('Проект и результаты сохранены.',flush=True)
    if any(not c['passed'] for c in evidence.checks):
        raise RuntimeError('Есть непройденные проверки')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path('/lab/verification'))
    parser.add_argument('--project-id',default=PROJECT_ID)
    args=parser.parse_args(); PROJECT_ID=args.project_id; BASE=f'/projects/{PROJECT_ID}'
    run(args.output)
