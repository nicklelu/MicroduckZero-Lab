"""Exercise the stock client through its CLI against a local JSON-RPC peer."""
import json
import os
from pathlib import Path
import pty
import socket
import subprocess
import tempfile
import time
import unittest

CLIENT = Path(__file__).resolve().parents[1]/".cache/runtime/client-test"


class StockTest(unittest.TestCase):
    def invoke(self, *args, case="normal", expected=0):
        with tempfile.TemporaryDirectory() as folder, socket.socket(socket.AF_UNIX) as listener:
            path = str(Path(folder)/"robot.sock")
            listener.bind(path)
            listener.listen()
            listener.settimeout(3)
            master, slave = pty.openpty()
            self.addCleanup(os.close, master)
            self.addCleanup(os.close, slave)
            self.requests = []
            with subprocess.Popen([CLIENT, "stock", *args], stdin=slave,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    env=dict(os.environ, MZ_TEST_STOCK=path)) as child:
                peer, _ = listener.accept()
                with peer, peer.makefile("rb") as stream:
                    peer.settimeout(3)
                    self.serve(peer, stream, case)
                out, err = child.communicate(timeout=4)
            self.assertEqual(child.returncode, expected, (args, case, out, err, self.requests))
            return out.decode()+err.decode()

    def serve(self, peer, stream, case):
        names=["kick_left","running"] if case!="missing" else ["kick_left"]
        active=[] if case=="unloaded" else names
        def send(**kwargs):
            peer.sendall(json.dumps(dict(jsonrpc="2.0", **kwargs)).encode()+b"\n")

        def frame(label):
            msg=dict(t_ns=time.clock_gettime_ns(time.CLOCK_MONOTONIC), policy=label,
                safety=dict(fallen=case=="fall",limp=False,picked_up=False,gravity=[0,0,-1]),
                move=dict(requested=[0,0,0],applied=[0,0,0]))
            if case=="steering":
                msg["move"]["requested"][0]=.2
            if case=="stale":
                msg["t_ns"]-=2_000_000_000
            send(method="robot.state",params=msg)

        for line in stream:
            obj=json.loads(line)
            method=obj["method"]
            self.requests.append(method)
            self.assertEqual(obj["id"],len(self.requests))
            self.assertEqual(obj["jsonrpc"],"2.0")
            if method=="hello":
                self.assertEqual(obj["params"]["api_version"],79)
                result={"api_version":79}
            elif method=="robot.skills":
                entries=[dict(name=x,duration=.5,unwind_s=.2) for x in names]
                if case=="broken":
                    entries[-1]["error"]="missing file"
                if case=="duplicate":
                    entries.append(entries[-1])
                if case=="seated":
                    entries[-1]["entry_pose"]="seated"
                if case=="unbounded":
                    entries[-1].pop("duration")
                result={"skills":entries,"built_in":["sit_toggle"]}
            elif method=="robot.policies":
                result=dict(enabled=True,mode="walk",homed=True,sitting=False,skills=active)
            elif method=="robot.health":
                result=dict(healthy=True,bus=dict(consecutive_errors=0),
                            imu=dict(ready=case!="imu",consecutive_stale_blocks=0))
            elif method=="robot.subscribe":
                send(id=obj["id"],result=dict(accepted=True,skills=active))
                for _ in range(5):
                    time.sleep(.005)
                    frame("stand")
                    if case in ("fall","steering","stale"):
                        return
                continue
            elif method=="robot.do":
                self.assertEqual(obj["params"],{"skill":"running"})
                if case=="disconnect":
                    return
                frame("stand")  # notifications can arrive before the acknowledgement
                send(id=obj["id"],result={"accepted":case!="denied"})
                if case=="denied":
                    return
                if case!="ignored":
                    frame("running")
                    frame("running:unwind")
                if case!="lost":
                    for _ in range(5):
                        time.sleep(.003)
                        frame("walk")
                return
            else:
                self.fail(f"Unexpected stock operation {method}")
            send(id=obj["id"],result=result)

    def test_inspection_does_not_move(self):
        self.assertIn("running",self.invoke("list"))
        self.assertIn("No unique usable",self.invoke("list",case="missing"))
        self.assertIn("No action requested",self.invoke("check","running"))
        self.assertNotIn("robot.do",self.requests)
        self.assertIn("idle",self.invoke("status"))
        self.assertNotIn("robot.do",self.requests)

    def test_live_needs_explicit_tty_and_name(self):
        for args in (["do","running"], ["do","running","--live"], ["do",'bad"name',"--live"]):
            p=subprocess.run([CLIENT,"stock",*args],stdin=subprocess.DEVNULL,capture_output=True)
            self.assertEqual(p.returncode,2)

    def test_unsafe_or_unavailable_never_requests_action(self):
        for case in ("missing","unloaded","duplicate","broken","unbounded","seated",
                     "imu","fall","steering","stale"):
            with self.subTest(case=case):
                self.invoke("do","running","--live",case=case,expected=3)
                self.assertNotIn("robot.do",self.requests)

    def test_one_request_and_observed_return(self):
        self.assertIn("Observed return", self.invoke("do","running","--live"))
        self.assertEqual(self.requests.count("robot.do"),1)
        for case in ("denied","ignored","disconnect","lost"):
            with self.subTest(case=case):
                output=self.invoke("do","running","--live",case=case,expected=3)
                self.assertNotIn("Observed return",output)
                self.assertEqual(self.requests.count("robot.do"),1)


if __name__=="__main__":
    unittest.main()
