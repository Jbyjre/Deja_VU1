"""probe.py NAME SECONDS: tries the router once a second and notes the answer."""
import errno, os, socket, sys, time
name, seconds, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
target = open(os.path.join(out, "target.txt")).read().split()
if len(sys.argv) > 4:                     # the launcher's part: start the real one and leave
    import subprocess
    subprocess.Popen([sys.executable, __file__, name, str(seconds), out], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(int(sys.argv[4]))
    sys.exit()
begin, last = time.time(), None
with open(os.path.join(out, name + ".txt"), "a", buffering=1) as f:
    f.write("pid %d ppid %d %s\n" % (os.getpid(), os.getppid(), sys.executable))
    while time.time() - begin < seconds:
        t = time.time()
        s = socket.socket(); s.settimeout(3)
        try:
            s.connect((target[0], int(target[1]))); r = "connected"
        except socket.timeout: r = "timeout"
        except OSError as e: r = errno.errorcode.get(e.errno, str(e.errno))
        s.close()
        try:
            u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); u.settimeout(1)
            u.sendto(b"\0" * 12 + b"\x05_http\x04_tcp\x05local\0\0\x0c\0\x01", ("224.0.0.251", 5353)); m = "sent"
        except OSError as e: m = errno.errorcode.get(e.errno, str(e.errno))
        u.close()
        if (r, m) != last:
            f.write("%5.1f s  router %s (%.0f ms)  multicast %s  ppid %d\n" % (t - begin, r, (time.time() - t) * 1000, m, os.getppid()))
            last = (r, m)
        time.sleep(1)
    f.write("%5.1f s  end, still %s\n" % (time.time() - begin, last))
