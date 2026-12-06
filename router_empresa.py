#!/usr/bin/env python3
from mininet.topo import Topo
from mininet.net import Mininet
from mininet.node import Node
from mininet.log import setLogLevel, info
from mininet.cli import CLI

class LinuxRouter(Node):
    def config(self, **params):
        super(LinuxRouter, self).config(**params)
        self.cmd('sysctl net.ipv4.ip_forward=1')
        # Neteja i política per defecte DROP a FORWARD
        self.cmd('iptables -F FORWARD')
        self.cmd('iptables -P FORWARD DROP')
        # Permetre trànsit de retorn de connexions ja establertes
        self.cmd('iptables -A FORWARD -m state --state ESTABLISHED,RELATED -j ACCEPT')
        # a) IT (192.168.1.0/24) -> accés complet als servidors (192.168.100.0/24)
        self.cmd('iptables -A FORWARD -s 192.168.1.0/24 -d 192.168.100.0/24 -j ACCEPT')
        # b) HR (10.0.0.0/8) -> només accés HTTP (port 80) al webserver (192.168.100.10)
        self.cmd('iptables -A FORWARD -s 10.0.0.0/8 -d 192.168.100.10 -p tcp --dport 80 -j ACCEPT')
        # c) Marketing (172.16.0.0/12) -> cap accés (bloquejat per política DROP)

    def terminate(self):
        self.cmd('sysctl net.ipv4.ip_forward=0')
        super(LinuxRouter, self).terminate()

class NetworkTopo(Topo):
    def build(self, **_opts):
        router = self.addNode('r0', cls=LinuxRouter, ip='192.168.1.1/24')

        s1 = self.addSwitch('s1') # IT
        s2 = self.addSwitch('s2') # Marketing
        s3 = self.addSwitch('s3') # HR
        s4 = self.addSwitch('s4') # Servidors

        # Enllaços del Router a cada subxarxa
        self.addLink(s1, router, intfName2='r0-eth1', params2={'ip': '192.168.1.1/24'})
        self.addLink(s2, router, intfName2='r0-eth2', params2={'ip': '172.16.0.1/12'})
        self.addLink(s3, router, intfName2='r0-eth3', params2={'ip': '10.0.0.1/8'})
        self.addLink(s4, router, intfName2='r0-eth4', params2={'ip': '192.168.100.1/24'})

        # Departament IT
        h1 = self.addHost('h1', ip='192.168.1.100/24', defaultRoute='via 192.168.1.1')
        h2 = self.addHost('h2', ip='192.168.1.101/24', defaultRoute='via 192.168.1.1')
        self.addLink(h1, s1)
        self.addLink(h2, s1)

        # Departament Marketing
        h3 = self.addHost('h3', ip='172.16.0.100/12', defaultRoute='via 172.16.0.1')
        h4 = self.addHost('h4', ip='172.16.0.101/12', defaultRoute='via 172.16.0.1')
        self.addLink(h3, s2)
        self.addLink(h4, s2)

        # Departament HR (inclou h5 i h6 segons diagrama)
        h5 = self.addHost('h5', ip='10.0.0.100/8', defaultRoute='via 10.0.0.1')
        h6 = self.addHost('h6', ip='10.0.0.101/8', defaultRoute='via 10.0.0.1')
        self.addLink(h5, s3)
        self.addLink(h6, s3)

        # Xarxa de Servidors
        web = self.addHost('webserver', ip='192.168.100.10/24', defaultRoute='via 192.168.100.1')
        db = self.addHost('dbserver', ip='192.168.100.20/24', defaultRoute='via 192.168.100.1')
        files = self.addHost('fileserver', ip='192.168.100.30/24', defaultRoute='via 192.168.100.1')
        self.addLink(web, s4)
        self.addLink(db, s4)
        self.addLink(files, s4)

def run():
    topo = NetworkTopo()
    net = Mininet(topo=topo, waitConnected=True)
    net.start()

    # Arrencada del servidor web corporatiu
    net['webserver'].cmd('echo "<h1>Servidor Web Corporatiu</h1>" > /tmp/index.html')
    net['webserver'].cmd('python3 -m http.server 80 --directory /tmp/ > /dev/null 2>&1 &')

    info(net['r0'].cmd('iptables -L FORWARD -v -n'))
    CLI(net)
    net.stop()

if __name__ == '__main__':
    setLogLevel('info')
    run()