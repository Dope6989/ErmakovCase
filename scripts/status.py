"""Проверки сервисов и контрольного письма. Вызываются через lab.py."""
import datetime
import html
import json
from pathlib import Path
import re
import time
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler

ROOT = Path(__file__).resolve().parents[1]


def services_for(settings, compose):
    raw = compose(settings, 'ps', '--all', '--format', 'json', capture=True).decode().strip()
    return json.loads(raw) if raw.startswith('[') else [json.loads(row) for row in raw.splitlines() if row.strip()]


def published(services, service, internal, external):
    """HTTP 200 может прийти и от соседней копии. Проверяем привязку в Compose."""
    return any(item['Service'] == service and item['State'] == 'running'
               and port.get('URL') == '127.0.0.1' and port.get('Protocol') == 'tcp'
               and str(port.get('TargetPort')) == str(internal)
               and str(port.get('PublishedPort')) == str(external)
               for item in services for port in (item.get('Publishers') or []))


def status(settings, compose):
    project = settings['COMPOSE_PROJECT_NAME']
    services = services_for(settings, compose)
    rows = []
    allok = sorted(s['Service'] for s in services)==['mailpit','moodle','postgres']
    for item in sorted(services,key=lambda s:s['Service']):
        ports = [f"{p['URL']}:{p['PublishedPort']} → {p['TargetPort']}" for p in (item.get('Publishers') or []) if p.get('PublishedPort')]
        if item['State']!='running' or item.get('Health')!='healthy':
            allok = False
        rows.append([item['Name'],item['Image'],item['State'],item.get('Health') or '—',', '.join(ports) or 'Внутри сети'])
    class LocalOnly(HTTPRedirectHandler):
        def redirect_request(self,req,fp,code,msg,headers,newurl):
            if not newurl.startswith(self.origin+'/'):
                raise ValueError('Перенаправление за пределы ожидаемого адреса')
            return super().redirect_request(req,fp,code,msg,headers,newurl)
    checks = []
    for title,key,internal,route in [('Moodle','PORT',8080,'/login/index.php'),('Mailpit','MAIL_PORT',8025,'/')]:
        origin = 'http://localhost:'+settings[key]
        if not published(services, title.lower(), internal, settings[key]):
            checks.append([title, origin+route, 'Нет привязки к этому проекту. Проверьте ' + key + ' в settings.env'])
            allok = False
            continue
        redirects = LocalOnly()
        redirects.origin = origin
        opener = build_opener(ProxyHandler({}), redirects)
        try:
            with opener.open(origin+route,timeout=12) as res:
                status = f'HTTP {res.status}'
                if res.status!=200 or (key=='PORT' and b'id="loginbtn"' not in res.read()):
                    allok = False
                    status += ' · проверьте страницу'
        except (OSError,ValueError) as error:
            status = type(error).__name__
            allok = False
        checks.append([title,origin+route,status])
    now = datetime.datetime.now(datetime.timezone.utc).strftime('%d.%m.%Y %H:%M:%S UTC')
    print(project, now)
    for row in rows+checks:
        print('  '.join(row))
    def tr(values,tag='td'):
        return '<tr>'+''.join(f'<{tag}>{html.escape(v)}</{tag}>' for v in values)+'</tr>'
    title = 'Сервисы готовы' if allok else 'Проверьте сервисы'
    doc = f"""<!doctype html><html lang="ru"><meta charset="utf-8"><title>{title}</title>
    <style>
    body{{font:17px/1.5 system-ui,sans-serif;color:#142e43;background:#f3f6f9;margin:5%}}
    h1{{font-size:38px;margin:6px 0 0}}h2{{margin:32px 0 12px;font-size:21px}}
    small{{color:#40637c;font-size:15px}}table{{border-collapse:collapse;width:100%;background:white}}
    td,th{{text-align:left;padding:15px 14px;border-bottom:1px solid #d5e0e9}}
    th{{background:#163855;color:white;font-size:15px}}td:first-child{{font-weight:600}}
    code{{font-size:15px}}p{{margin:6px 0}} </style>
    <small>MOODLE &nbsp; / &nbsp; {html.escape(project)} &nbsp; / &nbsp; {now}</small>
    <h1>{title}</h1>
    <h2>Контейнеры</h2><table>
    {tr(['Контейнер','Образ','Состояние','Проверка','Порты'],'th')}
    {''.join(tr(row) for row in rows)}</table>
    <h2>Проверка с компьютера</h2><table>
    {tr(['Сервис','Адрес','Ответ'],'th')}{''.join(tr(row) for row in checks)}
    </table><p><small>Источник — <code>docker compose ps --all --format json</code> и локальные HTTP-запросы.</small></p></html>"""
    private = ROOT/'.local'
    private.mkdir(mode=0o700,exist_ok=True)
    (private/'status.html').write_text(doc,encoding='utf-8')
    if not allok:
        raise SystemExit('Проверьте сервисы и порты. После изменения settings.env выполните python3 lab.py up.')


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


LETTER_SUBJECT = 'COURSE1 — проверка почты Moodle'
LETTER_TEXT = ('Анна, это тестовое письмо из учебного курса. '
               'Получение письма в Mailpit подтверждает работу локальной почты.')


def control_letter(subject, recipients, text):
    # Moodle может добавить к теме название сайта в квадратных скобках.
    subject = re.sub(r'^\[[^\]\r\n]+\]\s+', '', subject, count=1)
    return (recipients == ['anna@example.com'] and subject == LETTER_SUBJECT
            and ' '.join(text.split()) == LETTER_TEXT)


def mailpit(port, path):
    origin = 'http://127.0.0.1:' + port + '/api/v1/'
    http = build_opener(ProxyHandler({}), NoRedirect())
    with http.open(origin + path, timeout=5) as reply:
        return json.load(reply)


def messages(port):
    return mailpit(port, 'messages?limit=100')['messages']


def find_letter(port, previous):
    for m in messages(port):
        if m['ID'] in previous:
            continue
        if not m['Subject'].endswith(LETTER_SUBJECT) or m.get('Cc') or m.get('Bcc'):
            continue
        recipients = [t['Address'] for t in (m.get('To') or [])]
        if recipients != ['anna@example.com'] or not re.fullmatch('[a-zA-Z0-9_-]+', m['ID']):
            continue
        body = mailpit(port, 'message/' + m['ID'])
        if control_letter(m['Subject'], recipients, body.get('Text', '')):
            return m


def check_mail(port, send=None):
    # При отправке подтверждаем только новое сообщение. Команда inbox читает уже доставленные.
    previous = set()
    if send is not None:
        previous = {m['ID'] for m in messages(port)}
        send()
    deadline = time.monotonic() + 10
    while True:
        letter = find_letter(port, previous)
        if letter:
            print('Mailpit подтвердил тему, текст и получателя anna@example.com. Время:', letter['Created'])
            print('ID письма в Mailpit:', letter['ID'])
            return
        if send is None:
            raise SystemExit('В последних 100 письмах контрольное сообщение не найдено. Проверьте ящик и время отправки.')
        if time.monotonic() >= deadline:
            raise SystemExit('Новое письмо не появилось в Mailpit за 10 секунд. Проверьте python3 lab.py settings.')
        time.sleep(0.5)
