"""Запустить сохранённые ПК лабораторной на локальном сервере GNS3."""
from gns3 import Controller
from open_experiment import PROJECT_ID

api = Controller('http://127.0.0.1:3082/v2')
base = f'/projects/{PROJECT_ID}'
if api.get(base)['status'] == 'closed':
    api.post(base + '/open')
for node in api.get(base + '/nodes'):
    if node['node_type'] == 'vpcs' and node['status'] != 'started':
        api.post(f"{base}/nodes/{node['node_id']}/start", {})
print('ПК запущены. Консоли:')
for node in api.get(base + '/nodes'):
    if node['node_type'] == 'vpcs':
        print(f"{node['name']}: 127.0.0.1:{node['console']}")
