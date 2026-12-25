"""Finds printers on the home network and tests an address before it is added.
Standard library only.

1. mDNS. Snapmaker's U1 build announces `_snapmaker._tcp.local.` with its
   address in the TXT record (github.com/Snapmaker/u1-moonraker a308cfa,
   moonraker/components/zeroconf.py); stock Moonraker announces
   `_moonraker._tcp.local.`. The question goes out from an ordinary port, so
   the answers come straight back (RFC 6762, "legacy unicast").
2. Where a router drops multicast, every address of this computer's home
   networks (private /24s only) is tried on port 7125.
3. With wider=True, also the ranges home routers commonly hand out, for a
   printer behind a second router or mesh, and the Tailscale network: each
   online device and the home networks it shares.

Whatever turns up is asked what it is (GET /server/info,
/printer/objects/list), so the list holds only real Moonrakers and says which
are U1s and which need an API key.
"""

import errno
import ipaddress
import random
import re
import select
import socket
import struct
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import outbound
import remote
from moonraker_transport import device_name_from

MOONRAKER_PORT = 7125
SERVICES = ("_snapmaker._tcp.local.", "_moonraker._tcp.local.")
MDNS_ADDR = ("224.0.0.251", 5353)
_lock = threading.Lock()


# multicast DNS

def _encode_name(name):
    out = b""
    for label in name.rstrip(".").split("."):
        raw = label.encode("utf-8")
        out += bytes([len(raw)]) + raw
    return out + b"\x00"


def build_query(services=SERVICES):
    """One DNS question per service: PTR, class IN with the unicast bit."""
    header = struct.pack(">HHHHHH", random.randint(0, 0xFFFF), 0, len(services), 0, 0, 0)
    return header + b"".join(_encode_name(s) + struct.pack(">HH", 12, 0x8001) for s in services)


def _read_name(data, pos, depth=0):
    labels = []
    while True:
        if pos >= len(data) or depth > 20:
            raise ValueError("name runs past the packet")
        length = data[pos]
        if length & 0xC0 == 0xC0:                     # a pointer to a name earlier on
            target = ((length & 0x3F) << 8) | data[pos + 1]
            name, _ = _read_name(data, target, depth + 1)
            labels.append(name)
            return ".".join(l for l in labels if l), pos + 2
        if length == 0:
            return ".".join(labels), pos + 1
        labels.append(data[pos + 1:pos + 1 + length].decode("utf-8", "replace"))
        pos += 1 + length


def parse_response(data):
    """The records in one mDNS answer: {"ptr": [...], "srv": {}, "txt": {}, "a":
    {}}."""
    out = {"ptr": [], "srv": {}, "txt": {}, "a": {}}
    if len(data) < 12:
        return out
    _id, flags, qd, an, ns, ar = struct.unpack(">HHHHHH", data[:12])
    pos = 12
    for _ in range(qd):
        _, pos = _read_name(data, pos)
        pos += 4
    for _ in range(an + ns + ar):
        name, pos = _read_name(data, pos)
        rtype, _cls, _ttl, rdlen = struct.unpack(">HHIH", data[pos:pos + 10])
        pos += 10
        rdata = data[pos:pos + rdlen]
        if rtype == 12:                                            # PTR
            out["ptr"].append(_read_name(data, pos)[0])
        elif rtype == 33 and rdlen >= 6:                           # SRV
            _prio, _weight, port = struct.unpack(">HHH", rdata[:6])
            out["srv"][name] = {"port": port, "target": _read_name(data, pos + 6)[0]}
        elif rtype == 16:                                          # TXT
            props, i = {}, 0
            while i < len(rdata):
                n = rdata[i]
                item = rdata[i + 1:i + 1 + n].decode("utf-8", "replace")
                key, _, value = item.partition("=")
                props[key] = value
                i += 1 + n
            out["txt"][name] = props
        elif rtype == 1 and rdlen == 4:                            # A
            out["a"][name] = socket.inet_ntoa(rdata)
        pos += rdlen
    return out


def _from_records(records):
    """Printers in a merged set of records: [{"ip", "port", "name", "u1"}]."""
    found = []
    for instance in records["ptr"]:
        srv = records["srv"].get(instance, {})
        txt = records["txt"].get(instance, {})
        ip = txt.get("ip") or records["a"].get(srv.get("target", ""))
        if not ip:
            continue
        snapmaker = instance.endswith("_snapmaker._tcp.local")
        # The U1's record advertises its LAN MQTT port; Moonraker is on 7125.
        port = MOONRAKER_PORT if snapmaker else srv.get("port") or MOONRAKER_PORT
        found.append({
            "ip": ip, "port": port, "name": txt.get("device_name") or instance.split(".")[0],
            "u1": snapmaker or txt.get("machine_type", "").upper().startswith("U1"),
            # The U1 announces its serial number (u1-moonraker zeroconf.py "sn").
            "serial": (txt.get("sn") or "").strip().upper()[:40] or None
        })
    return found


BLOCKED = ("macOS keeps Deja Vu1 off your home network, so it can't reach the printer. In System "
           "Settings, Privacy & Security, Local Network, switch on Deja Vu1")


def network_blocked():
    """Whether macOS keeps Deja Vu1 off the home network. macOS 15 and newer ask
    the first time a program sends something there; until somebody presses Allow
    they refuse every packet at once. Asking this brings the question up."""
    if sys.platform != "darwin":
        return False
    address = home_address()
    if not address:
        return False
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP) as sock:
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(address))
            sock.sendto(build_query(), MDNS_ADDR)
    except OSError as exc:
        return exc.errno == errno.EHOSTUNREACH
    return False


def ask_network(wait=1.5):
    """Ask over mDNS from every home-network connection this computer has (Wi-Fi
    and a cable can be on different networks). Returns what answered."""
    records = {"ptr": [], "srv": {}, "txt": {}, "a": {}}
    socks = []
    for addr in home_addresses() or [""]:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        except OSError:
            continue
        try:
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
            if addr:
                # Out of this connection, and the answers back to it (RFC 6762
                # legacy unicast).
                sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(addr))
            sock.bind((addr, 0))
            sock.setblocking(False)
            sock.sendto(build_query(), MDNS_ADDR)
            socks.append(sock)
        except OSError:
            sock.close()
    try:
        end = time.monotonic() + wait
        while socks and time.monotonic() < end:
            ready, _, _ = select.select(socks, [], [], 0.25)
            for sock in ready:
                try:
                    data, _ = sock.recvfrom(9000)
                    got = parse_response(data)
                except (OSError, ValueError, struct.error, IndexError):
                    continue
                records["ptr"] += [p for p in got["ptr"] if p not in records["ptr"]]
                for k in ("srv", "txt", "a"):
                    records[k].update(got[k])
    finally:
        for sock in socks:
            sock.close()
    return _from_records(records)


# the home network, port 7125

HOME_RANGES = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")


def home_address():
    """This computer's address on a home network (RFC 1918), or None."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))           # picks the interface; sends nothing
            ip = ipaddress.ip_address(s.getsockname()[0])
    except (OSError, ValueError):
        return None
    return str(ip) if any(ip in ipaddress.ip_network(n) for n in HOME_RANGES) else None


def home_addresses():
    """Every home-network address of this computer, the one its internet traffic
    uses first. With a VPN, a virtual machine or two connections the first
    isn't always the one a phone can reach, so the phone screen offers the
    others too."""
    found = []
    first = home_address()
    if first:
        found.append(first)
    for name in (_mac_addresses() if sys.platform == "darwin" else _addresses_of_this_name()):
        try:
            ip = ipaddress.ip_address(name)
        except ValueError:
            continue
        if any(ip in ipaddress.ip_network(n) for n in HOME_RANGES) and str(ip) not in found:
            found.append(str(ip))
    return found[:6]


def _mac_addresses(run=subprocess.run):
    """The addresses of a Mac's Wi-Fi and cable connections. Looking up the
    Mac's own name instead would take up to 20 seconds, and macOS 15 and newer
    ask a second question for it, about "Python"."""
    try:
        said = run(["/sbin/ifconfig"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    found = []
    for part in re.split(r"^(?=\S)", said, flags=re.M):
        if re.match(r"en\d+:", part):
            found += re.findall(r"^\s+inet (\S+)", part, flags=re.M)
    return found


_by_name = {"thread": None, "found": [], "took": 0}


def _addresses_of_this_name(wait=1.0):
    """The addresses behind this computer's own name. A router that doesn't
    know the name can take 20 seconds to say so. This waits one second
    the first time and lets the lookup finish for the next caller."""
    def look():
        began = time.monotonic()
        try:
            infos = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
        except (OSError, UnicodeError):
            infos = []
        _by_name.update(found=[info[4][0] for info in infos], took=time.monotonic() - began)

    thread = _by_name["thread"]
    if thread is None or not thread.is_alive():
        thread = _by_name["thread"] = threading.Thread(target=look, daemon=True)
        thread.start()
        thread.join(wait if _by_name["took"] < wait else 0.05)
    return list(_by_name["found"])


def _three_numbers(ip):
    return ".".join(str(ip).split(".")[:3]) + ".x"


def network_hint(url, own=None):
    """Is a printer that doesn't answer on another network (a guest Wi-Fi, a
    second router)? Compares the first three numbers of both addresses. None
    when they match or when it can't tell. {"same": False|None, "printer":
    "10.0.0.5", "computer": ["192.168.1.20"], "words": "..."}. A router may
    still pass traffic between the two, and the words say so.
    """
    match = re.match(r"(?:[a-z]+://)?(\[[^\]]+\]|[^/:\s]+)", str(url or "").strip(), re.I)
    host = match.group(1).strip("[]") if match else ""
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return None
    if not any(ip in ipaddress.ip_network(n) for n in HOME_RANGES):
        return None
    mine = list(home_addresses() if own is None else own)
    if not mine:
        said = "This computer has no home-network address right now. Check that it is on Wi-Fi or a cable, then try again."
        return {"same": None, "printer": str(ip), "computer": [], "words": said, "short": said}
    if any(
        ipaddress.ip_network(f"{m}/24", strict=False)
        == ipaddress.ip_network(f"{ip}/24", strict=False)
        for m in mine
    ):
        return None
    where = " and ".join(sorted({_three_numbers(m) for m in mine}))
    return {
        "same": False, "printer": str(ip), "computer": mine,
        "short": f"It looks like a different network from this computer's ({where}). Printers says "
                 "what to try.",
        "words": f"The printer is at {ip}, and this computer is on {where}. These look like two "
                 "different networks (two Wi-Fi names, a guest network or a second router), and "
                 "many routers keep such networks apart. Easiest fix: put this computer and the "
                 "printer on the same Wi-Fi. If your router does pass traffic between them, check "
                 "that the printer is switched on. Look further, under Printer > All printers, and "
                 "Away from home, under Settings > Phone & away, cover other setups."
    }


def home_network():
    """This computer's own home-network /24, or None (no route, or not a home range)."""
    ip = home_address()
    if ip is None:
        return None
    # Only the three private ranges (RFC 1918); home_address checks.
    return ipaddress.ip_network(f"{ip}/24", strict=False)


def home_networks():
    """Every home-network /24 this computer is on (its main connection first), at most four."""
    nets = []
    for ip in home_addresses():
        net = ipaddress.ip_network(f"{ip}/24", strict=False)
        if net not in nets:
            nets.append(net)
    return nets[:4]


# Ranges home routers commonly hand out, tried only for a wider search.
COMMON_HOME_NETWORKS = ("192.168.0.0/24", "192.168.1.0/24", "192.168.2.0/24", "192.168.4.0/24",
                        "192.168.8.0/24", "192.168.10.0/24", "192.168.31.0/24", "192.168.50.0/24",
                        "192.168.68.0/24", "192.168.86.0/24", "192.168.100.0/24",
                        "192.168.178.0/24", "10.0.0.0/24", "10.0.1.0/24", "10.1.1.0/24",
                        "172.16.0.0/24",
                        )


def wider_places(tailnet=None):
    """Where else to look: [(network, why)] and single Tailscale addresses [(ip,
    why)]. A tailnet route larger than a /22 is skipped."""
    own = home_networks()
    nets = [(ipaddress.ip_network(n), "a range home routers often use")
            for n in COMMON_HOME_NETWORKS]
    nets = [(n, why) for n, why in nets if n not in own]
    hosts = []
    tailnet = remote.tailnet_places() if tailnet is None else tailnet
    for route in tailnet.get("routes") or []:
        try:
            net = ipaddress.ip_network(route, strict=False)
        except ValueError:
            continue
        if (net.prefixlen < 22
                or not any(net.subnet_of(ipaddress.ip_network(r)) for r in HOME_RANGES)):
            continue
        for sub in (net.subnets(new_prefix=24) if net.prefixlen < 24 else [net]):
            if sub not in own and sub not in [n for n, _ in nets]:
                nets.insert(0, (sub, "shared on your Tailscale network"))
    for peer in tailnet.get("peers") or []:
        for ip in peer.get("ips") or []:
            hosts.append((ip, f"{peer.get('name') or 'a device'} on your Tailscale network"))
    return nets[:24], hosts[:40]


def _open(ip, port, timeout):
    try:
        with socket.create_connection((str(ip), port), timeout=timeout):
            return True
    except OSError:
        return False


def sweep(network, port=MOONRAKER_PORT, timeout=0.4):
    """Every address on `network` with something listening on `port`."""
    return sweep_many([network], port, timeout)


def sweep_many(networks, port=MOONRAKER_PORT, timeout=0.4, singles=()):
    """Every address on these networks (and these single addresses) with something
    listening on `port`."""
    hosts = [h for net in networks
             for h in list(net.hosts())[:254]] + [ipaddress.ip_address(h) for h in singles]
    with ThreadPoolExecutor(max_workers=128) as pool:
        hits = pool.map(lambda h: (h, _open(h, port, timeout)), hosts)
        return [str(h) for h, ok in hits if ok]


# what is it?

_NOT_A_PRINTER = ("Something answered at that address, but it isn't a printer. The right address "
                  "is on the printer's screen, under Settings, Wi-Fi")


def probe(url, api_key=None, timeout=3.0):
    """Ask an address what it is. Returns {"ok", "url", "moonraker_version",
    "klippy_state", "u1", "toolheads", "needs_key", "error", "serial", "name"};
    name is the one set on the printer, None while it has the factory name."""
    url = str(url or "").strip().rstrip("/")
    headers = {"X-Api-Key": api_key} if api_key else None
    out = {"ok": False, "url": url, "moonraker_version": None, "klippy_state": None, "u1": None,
           "toolheads": None, "needs_key": False, "error": None, "serial": None, "name": None}
    info = outbound.send(
        f"{url}/server/info", "the printer", method="GET", headers=headers, timeout=timeout
    )
    if not info["ok"]:
        if info.get("status") in (401, 403):
            out["needs_key"] = True
            out["error"] = ("The printer answered and asks for a sign-in. Enter the username and "
                            "password from its web page (or its API key)")
        elif info.get("other_page") or info.get("status") == 404:
            out["error"] = _NOT_A_PRINTER
        elif info.get("status") in (502, 503, 504):
            out["error"] = ("The printer's web page answers, but the part Deja Vu1 talks to "
                            "(Moonraker) doesn't yet. If the printer was just switched on, wait a "
                            "minute and try again")
        elif network_blocked():
            out["error"] = BLOCKED
        else:
            out["error"] = info["error"]
        return out
    result = info["body"].get("result") if isinstance(info["body"], dict) else None
    if not isinstance(result, dict) or "klippy_state" not in result:
        out["error"] = _NOT_A_PRINTER
        return out
    out.update(ok=True,
               moonraker_version=result.get("moonraker_version"),
               klippy_state=result.get("klippy_state"))
    objects = outbound.send(
        f"{url}/printer/objects/list", "the printer", method="GET", headers=headers, timeout=timeout
    )
    names = ((objects["body"].get("result") or {}).get("objects", [])
             if objects["ok"] and isinstance(objects["body"], dict) else [])
    if names:
        out["toolheads"] = sum(1 for n in names
                               if n == "extruder" or (n.startswith("extruder") and n[8:].isdigit()))
        # print_task_config is Snapmaker's own object (u1-klipper).
        out["u1"] = "print_task_config" in names
    # Snapmaker's Moonraker reports the model and serial number (u1-moonraker
    # machine.py product_info). The serial identifies the same printer at a new
    # address.
    system = outbound.send(
        f"{url}/machine/system_info", "the printer", method="GET", headers=headers, timeout=timeout
    )
    if system["ok"] and isinstance(system["body"], dict):
        out["name"] = device_name_from(system["body"].get("result"))
        product = (((system["body"].get("result") or {}).get("system_info")
                    or {}).get("product_info") or {})
        if isinstance(product, dict):
            serial = str(product.get("serial_number") or "").strip().upper()[:40]
            out["serial"] = serial or None
            if str(product.get("machine_type") or "").strip().lower() == "snapmaker u1":
                out["u1"] = True
    if out["klippy_state"] != "ready":
        out["error"] = f"Moonraker is running, but Klipper is {out['klippy_state']}. The printer may still be starting"
    return out


def key_from_login(url, username, password, timeout=6.0):
    """Read the printer's Moonraker API key with its username and password, for
    printers whose web page asks for a login (the Extended Firmware's "Web
    Authentication").

    From Moonraker's source (components/authorization.py): POST /access/login
    {username, password, source} -> {"token", ...}, then GET /access/api_key
    with "Authorization: Bearer <token>". The password is used for these two
    requests and not saved; the key is.
    """
    url = str(url or "").strip().rstrip("/")
    username = str(username or "").strip()
    if not username or not password:
        raise ValueError("Enter the username and password you use for the printer's web page")
    login = outbound.send(f"{url}/access/login",
                          "the printer",
                          method="POST",
                          timeout=timeout,
                          payload={
                              "username": username, "password": str(password), "source": "moonraker"
                          })
    if not login["ok"]:
        reason = login["error"] or ""
        if (login.get("status") in (400, 401, 403, 404) or "Invalid Password" in reason
                or "Unregistered" in reason):
            raise ValueError("The printer didn't accept that username and password. "
                             "Check them on the printer's own web page and try again")
        raise ValueError(reason or "The printer didn't answer the sign-in")
    body = login.get("body")
    token = ((body or {}).get("result") or {}).get("token") if isinstance(body, dict) else None
    if not isinstance(token, str) or not token:
        raise ValueError("The printer answered the sign-in, but without a sign-in token")
    key = outbound.send(f"{url}/access/api_key", "the printer", method="GET", timeout=timeout,
                        headers={"Authorization": f"Bearer {token}"})
    result = key["body"].get("result") if key["ok"] and isinstance(key.get("body"), dict) else None
    if not isinstance(result, str) or not re.fullmatch(r"[A-Za-z0-9_\-]{8,128}", result):
        raise ValueError(
            key.get("error") or "The printer signed you in but didn't hand over its API key")
    return result


def discover(
        registered_urls=(), wait=1.5, sweep_network=True, hosts=None, wider=False, tailnet=None):
    """Everything that answers as Moonraker, checked. `hosts` (["127.0.0.1:7125",
    ...]) replaces the search, for tests."""
    if not _lock.acquire(blocking=False):
        raise ValueError("Already looking. Give it a few seconds")
    try:
        started = time.monotonic()
        candidates = {}
        how = []
        if hosts is not None:
            for h in hosts:
                ip, _, port = h.partition(":")
                candidates[(ip, int(port or MOONRAKER_PORT))] = {
                    "name": None, "u1": None, "serial": None, "source": "given", "where": None
                }
        else:
            for f in ask_network(wait):
                candidates[(f["ip"], f["port"])] = {
                    "name": f["name"], "u1": f["u1"], "serial": f.get("serial"),
                    "source": "announced itself", "where": None
                }
            how.append("asked the network (mDNS)")
            nets = home_networks() if sweep_network else []
            for ip in sweep_many(nets):
                candidates.setdefault(
                    (ip, MOONRAKER_PORT), {
                        "name": None, "u1": None, "serial": None, "source": "port 7125 open",
                        "where": "this network"
                    })
            if nets:
                how.append(f"tried port {MOONRAKER_PORT} on " + ", ".join(str(n) for n in nets))
            elif sweep_network:
                how.append(
                    "couldn't tell which home network this computer is on, so didn't try addresses")
            if wider:
                far, singles = wider_places(tailnet)
                why = {}
                for net, reason in far:
                    why[str(net)] = reason
                for ip in sweep_many([n for n, _ in far],
                                     timeout=0.35,
                                     singles=[h for h, _ in singles]):
                    reason = (next((r for h, r in singles if h == ip), None) or next(
                        (why[str(n)] for n, _ in far if ipaddress.ip_address(ip) in n),
                        "further away"))
                    candidates.setdefault(
                        (ip, MOONRAKER_PORT), {
                            "name": None, "u1": None, "serial": None, "source": "port 7125 open",
                            "where": reason
                        })
                tail = sum(1 for _, r in far if "Tailscale" in r)
                how.append(f"looked further: {len(far)} more address ranges"
                           + (f" ({tail} shared on your Tailscale network)" if tail else "")
                           + (f" and {len(singles)} Tailscale devices" if singles else ""))
        known = {u.rstrip("/") for u in registered_urls}

        def check(item):
            (ip, port), seen = item
            url = f"http://{ip}:{port}"
            r = probe(url, timeout=2.5)
            return {**r, "ip": ip, "port": port, "name": r["name"] or seen["name"],
                    "source": seen["source"],
                    "where": seen.get("where"), "serial": r.get("serial") or seen.get("serial"),
                    "u1": r["u1"] if r["u1"] is not None else seen["u1"], "added": url in known}
        with ThreadPoolExecutor(max_workers=16) as pool:
            found = [r for r in pool.map(check, candidates.items()) if r["ok"] or r["needs_key"]]
        found.sort(key=lambda r: (not r["u1"], r["ip"]))
        return {
            "printers": found, "how": how, "seconds": round(time.monotonic() - started, 1),
            "wider": bool(wider), "blocked": not found and hosts is None and network_blocked()
        }
    finally:
        _lock.release()
