"""격리 실행 시험용 합성 응답. 루프백에서 요청 본문만 메모리에 보존한다."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from threading import Thread
from time import time
from urllib.parse import urlsplit


def _events(model, number, text):
    part = dict(type='output_text', text=text, annotations=[])
    message = dict(id=f'msg_test_{number}', type='message', role='assistant',
                   phase='final_answer', status='completed', content=[part])
    response = dict(id=f'resp_test_{number}', object='response', created_at=int(time()),
                    status='in_progress', model=model, output=[])
    message_pos = dict(output_index=0)
    text_pos = dict(message_pos, item_id=message['id'], content_index=0)
    usage = dict(input_tokens=1, output_tokens=1, total_tokens=2,
                 input_tokens_details=dict(cached_tokens=0),
                 output_tokens_details=dict(reasoning_tokens=0))
    events = [
        ('response.created', dict(response=response)),
        ('response.output_item.added', dict(message_pos, item=dict(message, status='in_progress', content=[]))),
        ('response.content_part.added', dict(text_pos, part=dict(part, text=''))),
        ('response.output_text.delta', dict(text_pos, delta=text)),
        ('response.output_text.done', dict(text_pos, text=text)),
        ('response.content_part.done', dict(text_pos, part=part)),
        ('response.output_item.done', dict(message_pos, item=message)),
        ('response.completed', dict(response=dict(response, status='completed', output=[message], usage=usage))),
    ]
    for seq, (name, fields) in enumerate(events):
        payload = json.dumps(dict(fields, type=name, sequence_number=seq))
        yield f'event: {name}\ndata: {payload}\n\n'.encode()


@contextmanager
def serve(reply):
    """Yield a /v1 base URL and the list of decoded synthetic Responses requests."""
    requests = []

    class Handler(BaseHTTPRequestHandler):
        timeout = 5

        def log_message(self, *args):
            pass

        def send(self, kind, body):
            self.send_response(200)
            self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if urlsplit(self.path).path.rstrip('/') != '/v1/models':
                return self.send_error(404)
            self.send('application/json', b'{"object":"list","data":[],"models":[]}')

        def do_POST(self):
            if urlsplit(self.path).path.rstrip('/') != '/v1/responses':
                return self.send_error(404)
            try:
                size = int(self.headers.get('Content-Length', '0'))
                if not 0 < size <= 8 * 1024 * 1024:
                    return self.send_error(413)
                request = json.loads(self.rfile.read(size))
                if not isinstance(request, dict):
                    return self.send_error(400)
            except ValueError:
                return self.send_error(400)
            requests.append(request)
            self.send('text/event-stream', b''.join(_events(request.get('model', 'test'), len(requests), reply)))

    with HTTPServer(('127.0.0.1', 0), Handler) as server:
        worker = Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        worker.start()
        try:
            yield f'http://127.0.0.1:{server.server_port}/v1', requests
        finally:
            server.shutdown()
            worker.join()
