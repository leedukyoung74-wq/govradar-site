"""Actual local HTTP wire/isolated Git E2E with a SYNTHETIC model server.

This is NOT a real Ollama-model inference test. No external network, accounts
or paid APIs are used. It proves URL, JSON contract, staged diff and commit.
"""
import importlib.util
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

FILE=Path(__file__).resolve().parents[1]/"tools/wmm_local_autocoder.py"
spec=importlib.util.spec_from_file_location("wmm_loopback",FILE)
M=importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


def git(repo,*args):
    return subprocess.run(["git",*args],cwd=repo,capture_output=True,text=True,check=True).stdout.strip()


class SyntheticOllamaHandler(BaseHTTPRequestHandler):
    received=[]
    def log_message(self,*args):
        return
    def reply(self,data):
        blob=json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(blob)))
        self.end_headers()
        self.wfile.write(blob)
    def do_GET(self):
        assert self.path=="/api/tags",self.path
        self.reply({"models":[{"name":M.CODER,"digest":"a"*64},{"name":M.REVIEWER,"digest":"b"*64}]})
    def do_POST(self):
        size=int(self.headers["Content-Length"])
        data=json.loads(self.rfile.read(size))
        if self.path=="/api/show":
            self.reply({"details":{"family":"qwen2" if data["model"]==M.CODER else "granite","format":"gguf"},"license":"Apache License Version 2.0, January 2004 TERMS AND CONDITIONS FOR USE "+("fixture "*200)})
            return
        assert self.path=="/api/generate",self.path
        self.received.append({"model":data["model"],"stream":data["stream"],"prompt":data["prompt"]})
        if data["model"]==M.CODER:
            output={"summary":"Make smoke code change", "edits":[{"path":"tools/demo.py","content":"VALUE = 42\n"}]}
        elif data["model"]==M.REVIEWER:
            output={"approved":True,"reason":"Offline synthetic independent review"}
        else:
            self.send_response(400);self.end_headers();return
        self.reply({"model":data["model"],"done":True,"response":json.dumps(output)})


class LocalHttpWire(unittest.TestCase):
    def test_legacy_research_models_rejected_before_network(self):
        self.assertEqual((M.CODER,M.REVIEWER),("qwen2.5-coder:1.5b","granite3.3:2b"))
        for tag in ("qwen2.5-coder:3b","qwen2.5:3b","llama3.2:3b","unknown"):
            with self.subTest(tag=tag),patch.object(M,"_read_local_ollama") as read:
                with self.assertRaisesRegex(M.Blocked,"MODEL_TAG_NOT_APPROVED_FOR_EVALUATION"):
                    M.ollama_json(tag,"test",{})
                read.assert_not_called()

    def test_metadata_hold_before_prompt(self):
        for failure in ("family","license","remote_host"):
            with self.subTest(failure=failure),patch.object(M,"evaluation_model_digests",return_value={M.CODER:"a"*64,M.REVIEWER:"b"*64}):
                data={"details":{"family":"qwen2","format":"gguf"},"license":"Apache License Version 2.0, January 2004 TERMS AND CONDITIONS FOR USE "+("fixture "*200)}
                if failure=="family": data["details"]["family"]="other"
                elif failure=="license": data["license"]="Qwen Research License"
                else: data["remote_host"]="example.invalid"
                with patch.object(M,"_read_local_ollama",return_value=json.dumps(data).encode()) as read:
                    with self.assertRaisesRegex(M.Blocked,"OLLAMA_MODEL_METADATA_HOLD"):
                        M.ollama_json(M.CODER,"private fixture",{})
                    self.assertEqual(read.call_count,1)
                    self.assertTrue(read.call_args.args[0].full_url.endswith("/api/show"))

    def test_duplicate_digest_hold(self):
        data={"models":[{"name":M.CODER,"digest":"a"*64},{"name":M.REVIEWER,"digest":"a"*64}]}
        with patch.object(M,"_read_local_ollama",return_value=json.dumps(data).encode()):
            with self.assertRaisesRegex(M.Blocked,"OLLAMA_MODEL_IDENTITY_HOLD"):
                M.evaluation_model_digests()

    def test_generation_response_identity(self):
        identity={M.CODER:"a"*64,M.REVIEWER:"b"*64}
        with patch.object(M,"screen_model_metadata",return_value=identity),patch.object(M,"_read_local_ollama",return_value=b'{"model":"other","done":true,"response":"{}"}'):
            with self.assertRaisesRegex(M.Blocked,"OLLAMA_RESPONSE_IDENTITY_OR_COMPLETION_HOLD"):
                M.ollama_json(M.CODER,"fixture",{})

    def test_synthetic_ollama_api_to_real_local_git_commit(self):
        SyntheticOllamaHandler.received=[]
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            repo=root/"repo"
            repo.mkdir()
            git(repo,"init","-q")
            (repo/"tools").mkdir()
            (repo/"tools/demo.py").write_text("VALUE = 1\n",encoding="utf-8")
            git(repo,"add",".")
            git(repo,"-c","user.name=QA","-c","user.email=qa@localhost","commit","-qm","seed")
            server=ThreadingHTTPServer(("127.0.0.1",0),SyntheticOllamaHandler)
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                with patch.object(M,"API",f"http://127.0.0.1:{server.server_port}"):
                    report=M.execute({"id":"WMM-HTTP-DEMO-001",
                                      "instruction":"Update VALUE variable from one to forty two.",
                                      "allowed_files":["tools/demo.py"],"test_mode":"static"},
                                     repo,root/"state")
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=3)
            self.assertEqual(report["status"],"LOCAL_REVIEWED_STATIC_ONLY",report)
            self.assertEqual([m["model"] for m in SyntheticOllamaHandler.received],[M.CODER,M.REVIEWER])
            self.assertTrue(all(m["stream"] is False for m in SyntheticOllamaHandler.received))
            self.assertIn("VALUE = 42",SyntheticOllamaHandler.received[1]["prompt"])
            self.assertEqual(git(Path(report["worktree"]),"show","HEAD:tools/demo.py"),"VALUE = 42")
            self.assertEqual((repo/"tools/demo.py").read_text(encoding="utf-8"),"VALUE = 1\n")

if __name__=="__main__":unittest.main()
