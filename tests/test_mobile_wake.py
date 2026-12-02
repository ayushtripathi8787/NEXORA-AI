import base64
import http.client
import json
import tempfile
import threading
import unittest
from unittest.mock import patch

from agent import Store
from nexora import api, wake
from nexora.mobile import MobileAccess
from server import build_server


class MobileWakeTests(unittest.TestCase):
    def test_mobile_listener_never_falls_back_to_loopback_access(self):
        with tempfile.TemporaryDirectory() as directory:
            mobile = MobileAccess("laptop.example.ts.net:8443")
            server = build_server(Store(directory),object(),0,mobile=mobile)
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                def get(host, **headers):
                    client=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=3)
                    try:
                        client.request("GET","/api/bootstrap",headers={"Host":host,**headers})
                        result=client.getresponse()
                        return result.status,result.read()
                    finally:
                        client.close()
                self.assertEqual(get(mobile.host)[0],401)
                self.assertEqual(get(f"127.0.0.1:{server.server_port}")[0],403)
                self.assertEqual(get(mobile.host,Authorization=mobile.authorization,Origin="https://other.invalid")[0],403)
                code,body=get(mobile.host,Authorization=mobile.authorization,Origin="https://"+mobile.host)
                self.assertEqual(code,200)
                self.assertFalse(json.loads(body)["wakeAvailable"])
            finally:
                server.shutdown()
                server.server_close()
                thread.join()

    def test_wake_route_returns_phrase_decision(self):
        payload={"pcm":base64.b64encode(bytes(32000)).decode()}
        with patch("nexora.integrations.transcribe",return_value="hey next aura"):
            self.assertTrue(api.handle(None,"/api/wake",payload)["detected"])
        self.assertFalse(wake.matches("hey"))
        self.assertFalse(wake.matches("hey next aura [unk]"))
        with self.assertRaises(ValueError):
            api.handle(None,"/api/wake",{"pcm":""})
