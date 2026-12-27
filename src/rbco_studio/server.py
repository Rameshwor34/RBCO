"""Local studio server. Keep historical event playback on /classic."""
import argparse
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import secrets
import threading
from urllib.parse import parse_qs, urlsplit

from rbco.command_center.api import _make_handler, RunStore, ApiError
from .controller import launch, spatial
from rbco.experiments.runner import git_commit
from .engine import Archive, encode, simulate
from .templates import PRESETS
from . import calibration, certify, insights, jobs, provenance

WEB = Path(__file__).with_name('web')
ASSETS = {'/studio.css':'text/css', '/studio.js':'text/javascript', '/scene.js':'text/javascript',
          '/icons.js':'text/javascript', '/scene2d.js':'text/javascript',
          '/dashboard.js':'text/javascript', '/evidence.js':'text/javascript', '/index.html':'text/html'}


def handler(root, revision):
    archive = Archive(root)
    token = secrets.token_hex(24)
    lock = threading.Lock()
    demo = simulate(PRESETS[0], revision)

    store = RunStore(root)

    class Studio(_make_handler(store)):
        def send_data(self, data, code=200, mime='application/json', headers=None):
            body = data if isinstance(data,bytes) else encode(data)
            self.send_response(code)
            self.send_header('Content-Type', mime+'; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            for name, value in (headers or {}).items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = urlsplit(self.path).path
            if path=='/classic':
                self.path = '/'
                return super().do_GET()
            if path=='/':
                path = '/index.html'
            if path in ASSETS:
                return self.send_data((WEB/path[1:]).read_bytes(),mime=ASSETS[path])
            if path=='/favicon.ico':
                return self.send_data(b'',204)
            if path=='/studio/bootstrap':
                return self.send_data(dict(token=token, presets=PRESETS, demo=demo))
            if path.startswith('/studio/provenance/'):
                try:
                    return self.send_data(provenance.run_provenance(archive.read(path.rsplit('/',1)[1]), root))
                except (ValueError,OSError):
                    return self.send_data({'error':'Run missing or damaged'},404)
            if path.startswith('/studio/job/'):
                job=jobs.get_job(path.rsplit('/',1)[1])
                if job is None:
                    return self.send_data({'error':'Job missing'},404)
                return self.send_data(job)
            if path.startswith('/studio/export/') and not path.endswith('/verify'):
                try:
                    key=path.rsplit('/',1)[1]
                    data=provenance.build_bundle(archive.read(key), root)
                    return self.send_data(data, 200, 'application/zip',
                                         {'Content-Disposition': f'attachment; filename="rbco-studio-{key}.zip"'})
                except (ValueError,OSError):
                    return self.send_data({'error':'Run missing or damaged'},404)
            if path.startswith('/studio/control/'):
                from urllib.parse import unquote
                try:
                    return self.send_data(spatial(store.event_log(unquote(path[16:]))))
                except (ApiError, KeyError, ValueError):
                    return self.send_data({'error':'Missing or unsupported controller log'},422)
            if path=='/studio/whatif':
                try:
                    index=int(parse_qs(urlsplit(self.path).query).get('index',['0'])[0])
                    return self.send_data(insights.whatif(index))
                except (ValueError, KeyError) as exc:
                    return self.send_data({'error':str(exc)},404)
            if path=='/studio/whatif.csv':
                try:
                    index=int(parse_qs(urlsplit(self.path).query).get('index',['0'])[0])
                    return self.send_data(insights.whatif_csv(index).encode('utf-8'),mime='text/csv')
                except (ValueError, KeyError) as exc:
                    return self.send_data({'error':str(exc)},404)
            if path.startswith('/studio/study/cell/'):
                try:
                    index=int(path.rsplit('/',1)[1])
                    return self.send_data(insights.study_cell(index))
                except (ValueError, KeyError) as exc:
                    return self.send_data({'error':str(exc)},404)
            if path.startswith('/studio/study/assets/'):
                name=path.rsplit('/',1)[1]
                if name not in insights.assets():
                    return self.send_data({'error':'Unknown study asset'},404)
                mime=('image/svg+xml' if name.endswith('.svg') else
                      'text/plain' if name.endswith(('.tex','.md','.txt')) else 'application/octet-stream')
                return self.send_data((insights.SERVICE/'assets'/name).read_bytes(),mime=mime)
            views = {'/studio/limits': insights.limits, '/studio/study': insights.study,
                     '/studio/calibration': calibration.table}
            if path in views:
                try:
                    return self.send_data(views[path]())
                except (OSError, ValueError, KeyError) as exc:
                    return self.send_data({'error': f'Stored artifact unavailable: {exc}'}, 422)
            if path=='/studio/history':
                with lock:
                    rows=[]
                    for p in archive.paths():
                        try:
                            run = archive.read(p.stem)
                            rows.append(dict(id=run['id'], name=run['config']['name'],
                                             policy=run['config']['policy'], seed=run['config']['seed'],
                                             risk=run['frames'][-1]['hits']/run['trials'], time=p.stat().st_mtime))
                        except (OSError, ValueError):
                            continue
                return self.send_data(rows)
            if path.startswith('/studio/runs/'):
                try:
                    with lock:
                        run = archive.read(path.split('/')[-1])
                except (ValueError,OSError):
                    return self.send_data({'error':'Run missing or damaged'},404)
                return self.send_data(run)
            return super().do_GET()

        def discard_body(self):
            # Read a small unread body before rejecting: closing a socket with unread
            # bytes makes Windows reset the connection, and the client loses the reply.
            self.close_connection=True
            try:
                size=int(self.headers.get('Content-Length','0'))
                self.connection.settimeout(10)
                while 0<size and size<=65536:
                    chunk=self.rfile.read(min(size,8192))
                    if not chunk:
                        break
                    size-=len(chunk)
            except (ValueError, OSError):
                pass

        def do_POST(self):
            if self.path.startswith('/studio/export/') and self.path.endswith('/verify'):
                if self.headers.get('X-Studio-Token')!=token:
                    self.discard_body()
                    return self.send_data({'error':'Refresh the page to connect to this engine.'},403)
                try:
                    size=int(self.headers.get('Content-Length','0'))
                    if not 0<size<=1048576:
                        raise ValueError('Bundle must fit in 1 MiB')
                    data=self.rfile.read(size)
                except (ValueError,OSError):
                    return self.send_data({'error':'Invalid bundle upload'},400)
                key=self.path[len('/studio/export/'):-len('/verify')]
                try:
                    archive.read(key)
                except (ValueError,OSError):
                    return self.send_data({'error':'Run missing or damaged'},404)
                result=provenance.verify_bundle(data, expected_id=key)
                return self.send_data({'error': result['error']}, 400) if not result['ok'] else self.send_data(result)
            if self.path not in ('/studio/run','/studio/control','/studio/certificate','/studio/certificate/panel','/studio/job') and not (self.path.startswith('/studio/job/') and self.path.endswith('/cancel')):
                return super().do_POST()
            if self.headers.get('Content-Type')!='application/json' or self.headers.get('X-Studio-Token')!=token:
                self.discard_body()
                return self.send_data({'error':'Refresh the page to connect to this engine.'},403)
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=16384:
                    self.discard_body()
                    raise ValueError('Scenario must fit in 16 KiB')
                self.connection.settimeout(10)
                cfg=json.loads(self.rfile.read(size))
                if self.path=='/studio/job':
                    if not isinstance(cfg,dict) or not isinstance(cfg.get('config'),dict):
                        raise ValueError('Job body must contain a config object')
                    count=cfg.get('count',1)
                    if not isinstance(count,int) or isinstance(count,bool):
                        raise ValueError('Job count must be an integer')
                    result=jobs.start_job(root,revision,cfg['config'],count,lock)
                    return self.send_data(result,202)
                if self.path.startswith('/studio/job/') and self.path.endswith('/cancel'):
                    key=self.path[len('/studio/job/'):-len('/cancel')]
                    result=jobs.cancel_job(key)
                    if result is None:
                        return self.send_data({'error':'Job missing'},404)
                    return self.send_data(result)
                if not lock.acquire(blocking=False):
                    return self.send_data({'error':'Engine busy. Retry shortly.'},429)
                try:
                    if self.path=='/studio/certificate':
                        result = certify.certify(cfg)
                    elif self.path=='/studio/certificate/panel':
                        result = certify.certificate_panel(cfg)
                    elif self.path=='/studio/control':
                        key = launch(root,cfg,revision)
                        result = spatial(store.event_log(key))
                    else:
                        result=archive.save(simulate(cfg,revision))
                finally:
                    lock.release()
            except (ValueError, TypeError, RecursionError, ApiError) as exc:
                return self.send_data({'error':str(exc)},400)
            except OSError:
                return self.send_data({'error':'Unable to read request or persist run.'},500)
            self.send_data(result)
    return Studio


def main(argv=None):
    parser=argparse.ArgumentParser(description='Local RBCO simulation studio')
    parser.add_argument('--results',type=Path,default=Path('experiments/results'))
    parser.add_argument('--host',choices=('0.0.0.0','127.0.0.1'),default='127.0.0.1')
    parser.add_argument('--port',type=int,default=8765)
    args=parser.parse_args(argv)
    with ThreadingHTTPServer((args.host,args.port), handler(args.results,git_commit())) as server:
        print(f'RBCO Studio: http://{args.host}:{args.port}',flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

if __name__ == '__main__':
    main()
