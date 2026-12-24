"""onprinter/scripts/net-keeper.sh: while Deja Vu1's screen stands in for Snapmaker's, the printer stays on the network.

Snapmaker's screen program is what loads the saved Wi-Fi network into the Wi-Fi service and starts SSH at start-up when
Root Access is on. These tests run the keeper one round at a time against stand-in Wi-Fi tools and check that it does
those jobs, never touches a working link and writes what it did in plain words.
"""
import os
import shutil
import stat
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEEPER = os.path.join(ROOT, "onprinter", "scripts", "net-keeper.sh")

# A stand-in wpa_cli: the Wi-Fi service's answers come from a file the test writes; every call is noted.
WPA_CLI = r"""#!/bin/sh
echo "wpa_cli $*" >> "$FAKE_CALLS"
[ -f "$FAKE_WIFI" ] || exit 1
case "$3" in
    status) cat "$FAKE_WIFI" ;;
    reconnect) echo OK ;;
esac
"""
RECORD = """#!/bin/sh
echo "$(basename "$0") $*" >> "$FAKE_CALLS"
"""
IW = r"""#!/bin/sh
echo "iw $*" >> "$FAKE_CALLS"
[ "$3" = "get" ] && cat "$FAKE_POWER"
exit 0
"""


@unittest.skipIf(os.name == "nt" or not shutil.which("sh"), "the network keeper is a printer shell "
                                                            "script")
class NetKeeperCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        p = lambda *n: os.path.join(self.tmp, *n)
        os.makedirs(p("net", "wlan0"))
        os.makedirs(p("bin"))
        self.calls, self.wifi, self.log = p("calls"), p("wifi"), p("logs", "dejavu1-network.log")
        self.saved, self.gui_config, self.power = p("saved.conf"), p("gui_config.json"), p("power")
        with open(self.saved, "w") as fh:
            fh.write('network={\n ssid="home"\n psk="secret"\n}\n')
        self.tool("wpa_cli", WPA_CLI)
        self.tool("wpa_supplicant", RECORD)
        self.tool("dhcpcd", RECORD)
        self.tool("ipstub", RECORD)
        self.tool("dmesg", "#!/bin/sh\ncat \"$FAKE_DMESG\" 2>/dev/null\n")
        self.tool("S50dropbear", RECORD)
        self.tool("iw", IW)
        self.write(self.power, "Power save: off\n")
        self.write(p("meminfo"), "MemTotal: 984000 kB\nMemAvailable: 500000 kB\n")
        b = lambda n: p("bin", n)
        self.env = dict(os.environ,
                        DEJAVU_FLAG=p("flag"),
                        DEJAVU_NET_PID=p("pid"),
                        DEJAVU_NET_LOG=self.log,
                        DEJAVU_NET_STATE=p("state"),
                        DEJAVU_SAVED_WIFI=self.saved,
                        DEJAVU_SYSTEM_WIFI=p("system.conf"),
                        DEJAVU_GUI_CONFIG=self.gui_config,
                        DEJAVU_DROPBEAR_INIT=b("S50dropbear"),
                        DEJAVU_NET_SYS=p("net"),
                        DEJAVU_WPA_CLI=b("wpa_cli"),
                        DEJAVU_WPA_SUP=b("wpa_supplicant"),
                        DEJAVU_IW=b("iw"),
                        DEJAVU_DHCPCD=b("dhcpcd"),
                        DEJAVU_IP=b("ipstub"),
                        DEJAVU_DMESG=b("dmesg"),
                        DEJAVU_WPA_RUN=p("run"),
                        DEJAVU_MEMINFO=p("meminfo"),
                        FAKE_CALLS=self.calls,
                        FAKE_WIFI=self.wifi,
                        FAKE_POWER=self.power,
                        FAKE_DMESG=p("dmesg.txt"),
                        DEJAVU_DOWN_NUDGE_S="0",
                        DEJAVU_DOWN_RESTART_S="0",
                        DEJAVU_GONE_RESTART_S="0",
                        DEJAVU_NO_ADDRESS_S="0")

    def tool(self, name, body):
        path = os.path.join(self.tmp, "bin", name)
        self.write(path, body)
        os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)

    @staticmethod
    def write(path, text):
        with open(path, "w") as fh:
            fh.write(text)

    def link(self, state="COMPLETED", address="192.168.1.20"):
        self.write(self.wifi, "wpa_state=%s\n%s" %
                   (state, "ip_address=%s\n" % address if address else ""))

    def round(self, **env):
        done = subprocess.run(["sh", KEEPER, "--once"],
                              env=dict(self.env, **env),
                              capture_output=True,
                              timeout=30,
                              universal_newlines=True)
        self.assertEqual(done.returncode, 0, done.stderr)

    def read(self, path):
        try:
            with open(path) as fh:
                return fh.read()
        except OSError:
            return ""

    def restarts(self):
        return [
            line for line in self.read(self.calls).splitlines()
            if line.startswith("wpa_supplicant ")
        ]

    def test_a_working_link_is_left_alone_and_its_address_noted(self):
        self.link()
        self.round()
        self.round()
        self.assertEqual(self.restarts(), [])
        self.assertNotIn("reconnect", self.read(self.calls))
        log = self.read(self.log)
        self.assertEqual(log.count("On Wi-Fi at 192.168.1.20."), 1)

    def test_a_changed_address_is_said_in_words(self):
        self.link(address="192.168.1.20")
        self.round()
        self.link(address="192.168.1.31")
        self.round()
        self.assertIn("The printer's address changed from 192.168.1.20 to 192.168.1.31",
                      self.read(self.log))

    def test_a_drop_is_given_time_then_a_reconnect_then_the_saved_network(self):
        self.link(state="DISCONNECTED", address="")
        self.round()
        self.assertIn("Wi-Fi dropped (the service says DISCONNECTED).", self.read(self.log))
        self.assertNotIn("reconnect", self.read(self.calls))
        self.round()
        self.assertIn("wpa_cli -i wlan0 reconnect", self.read(self.calls))
        self.assertEqual(self.restarts(), [])
        self.round()
        self.assertEqual(self.restarts(), ["wpa_supplicant -B -i wlan0 -c " + self.saved])
        self.assertIn("started again with the network saved on the printer", self.read(self.log))
        self.link()
        self.round()
        self.assertRegex(self.read(self.log), r"Wi-Fi is back after \d+ s\.")

    def test_restarts_back_off(self):
        self.link(state="SCANNING", address="")
        for _ in range(5):
            self.round()
        self.assertEqual(len(self.restarts()), 1,
                         "the service was started again more than once in two minutes")

    def test_a_service_that_stopped_is_started_with_the_saved_network(self):
        self.round()                                   # no answer from the Wi-Fi service at all
        self.assertIn("The Wi-Fi service stopped answering.", self.read(self.log))
        self.assertEqual(self.restarts(), [])
        self.round()
        self.assertEqual(self.restarts(), ["wpa_supplicant -B -i wlan0 -c " + self.saved])

    def test_with_no_saved_network_the_system_one_is_used_and_said(self):
        os.remove(self.saved)
        self.round()
        self.round()
        self.assertEqual(self.restarts(),
                         ["wpa_supplicant -B -i wlan0 -c " + self.env["DEJAVU_SYSTEM_WIFI"]])
        self.assertIn("No network is saved on the printer's own screen yet.", self.read(self.log))

    def test_power_saving_is_switched_off(self):
        self.link()
        self.write(self.power, "Power save: on\n")
        self.round()
        self.assertIn("iw dev wlan0 set power_save off", self.read(self.calls))
        self.assertIn("Wi-Fi power saving was on and is now off", self.read(self.log))

    def test_joined_with_no_address_asks_the_router_again(self):
        self.link(address="")
        self.round(DEJAVU_IP="/nonexistent")
        self.round(DEJAVU_IP="/nonexistent")
        self.assertIn("dhcpcd -n wlan0", self.read(self.calls))

    def test_root_access_on_starts_ssh_the_way_snapmakers_screen_does(self):
        self.link()
        self.write(self.gui_config, '{"system": {"open_root": 1, "language": "en"}}')
        self.round()
        self.assertIn("S50dropbear start --force", self.read(self.calls))
        # The stand-in starts nothing real, so the keeper says SSH didn't start, and doesn't try again at once.
        self.assertIn("Root Access is on but SSH didn't start", self.read(self.log))
        self.round()
        self.assertEqual(self.read(self.calls).count("S50dropbear start"), 1)

    def test_root_access_off_leaves_ssh_alone(self):
        self.link()
        self.write(self.gui_config, '{"system": {"open_root": 0}}')
        self.round()
        self.assertNotIn("S50dropbear", self.read(self.calls))

    def test_once_snapmakers_screen_is_back_it_does_nothing(self):
        self.write(self.env["DEJAVU_FLAG"], "asked for\n")
        self.link(state="DISCONNECTED")
        self.round()
        self.assertEqual(self.read(self.calls), "")

    def test_a_printer_without_wifi_is_left_alone(self):
        shutil.rmtree(os.path.join(self.tmp, "net", "wlan0"))
        self.round()
        self.assertNotIn("wpa_cli", self.read(self.calls))

    def test_low_memory_and_an_out_of_memory_stop_are_said(self):
        self.link()
        self.write(os.path.join(self.tmp, "meminfo"), "MemAvailable: 40000 kB\n")
        self.round()
        self.assertIn("The printer is low on memory: 39 MB free.", self.read(self.log))
        self.write(os.path.join(self.tmp, "dmesg.txt"),
                   "[1.0] Out of memory: Killed process 812 (moonraker) total-vm:1kB\n")
        self.round()
        self.assertIn("The printer ran out of memory and stopped a program (moonraker).",
                      self.read(self.log))

    def test_the_log_stays_short(self):
        self.link()
        os.makedirs(os.path.dirname(self.log), exist_ok=True)
        self.write(self.log, "old line\n" * 20000)
        self.round()
        self.assertLess(os.path.getsize(self.log), 70000)

    def test_the_start_script_runs_the_keeper_beside_the_screen(self):
        with open(os.path.join(ROOT, "onprinter", "scripts", "start.sh")) as fh:
            start = fh.read()
        self.assertIn('detach "$SCRIPTS/net-keeper.sh"', start)
        self.assertLess(start.index('detach "$SCRIPTS/net-keeper.sh"'),
                        start.index('detach "$SCRIPTS/screen-keeper.sh"'))


if __name__ == "__main__":
    unittest.main()
