#!/bin/sh
set -eu
mkdir -p /dev/net
test -c /dev/net/tun || mknod /dev/net/tun c 10 200
ip link show tap-r1 >/dev/null 2>&1 || ip tuntap add tap-r1 mode tap
ip link set tap-r1 up
sysctl -w net.ipv4.ip_forward=1
if test -f /lab/verification/summary.json; then
  for vlan in 90 100 110; do
    ip link show "tap-r1.$vlan" >/dev/null 2>&1 || ip link add link tap-r1 name "tap-r1.$vlan" type vlan id "$vlan"
    ip addr replace "10.$vlan.0.1/16" dev "tap-r1.$vlan"
    ip link set "tap-r1.$vlan" up
  done
  dnsmasq --conf-file=/lab/verification/dnsmasq.conf --log-facility=/lab/verification/dhcp-server.log
fi
exec python3 -m gns3server --config /lab/stand/open-server.conf
