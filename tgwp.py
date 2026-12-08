#!/usr/bin/env python3
"""Mini client Telegram via web per Windows Phone 8.1 (IE11). Solo rete di casa."""
import argparse, asyncio, base64, hmac, html, importlib.util, os, secrets, subprocess, sys

def ask_lang():
    for i, a in enumerate(sys.argv):
        if a.startswith("--lang="):
            return a[7:]
        if a == "--lang" and i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    c = input("Lingua / Language: [1] Italiano  [2] English: ").strip()
    return "en" if c == "2" else "it"


LANG = ask_lang()


def T(it, en):
    return en if LANG == "en" else it


HELP_IT = """
Come si usa:
  1. Crea api_id e api_hash su https://my.telegram.org (API development tools).
  2. Imposta le variabili (Linux o Termux, shell bash):
       export TG_API_ID=il_tuo_id
       export TG_API_HASH=il_tuo_hash
       export WEB_PASSWORD=una_password_a_tua_scelta
  3. Avvia: python3 tgwp.py
     Al primo avvio inserisci numero (+39...), codice ricevuto e password 2FA.
  4. Sul telefono, nella stessa rete, apri http://IP-DEL-COMPUTER:8080
     Utente: wp   Password: quella in WEB_PASSWORD

Trovare l'IP: hostname -I (Linux) oppure ifconfig (Termux).
Firewall su Fedora: sudo firewall-cmd --add-port=8080/tcp

Attenzione: HTTP senza cifratura, usalo solo su reti fidate e non esporlo
su Internet. Non condividere mai il file tgwp.session: apre il tuo account.
"""

HELP_EN = """
How to use:
  1. Create api_id and api_hash at https://my.telegram.org (API development tools).
  2. Set the variables (Linux or Termux, bash shell):
       export TG_API_ID=your_id
       export TG_API_HASH=your_hash
       export WEB_PASSWORD=a_password_you_choose
  3. Run: python3 tgwp.py
     On first run enter your number (+39...), the code you receive and 2FA password.
  4. On the phone, same network, open http://COMPUTER-IP:8080
     User: wp   Password: the one in WEB_PASSWORD

Find the IP: hostname -I (Linux) or ifconfig (Termux).
Fedora firewall: sudo firewall-cmd --add-port=8080/tcp

Warning: unencrypted HTTP, use only on trusted networks and never expose it
to the Internet. Never share tgwp.session: it opens your account.
"""


def check_deps():
    missing = [m for m in ("aiohttp", "telethon") if not importlib.util.find_spec(m)]
    if not missing:
        return
    print(T("Mancano queste dipendenze:", "Missing dependencies:"), ", ".join(missing))
    if input(T("Le installo ora? [s/N] ", "Install them now? [y/N] ")).strip().lower() not in ("s", "si", "y"):
        sys.exit(T("Installale con: ", "Install them with: ") + "pip install " + " ".join(missing))
    python = sys.executable
    if sys.prefix == sys.base_prefix:  # fuori da un venv: ne usa uno accanto allo script
        venv = os.path.join(os.path.dirname(os.path.abspath(__file__)), "venv")
        python = os.path.join(venv, "Scripts/python.exe" if os.name == "nt" else "bin/python")
        if not os.path.exists(python):
            subprocess.check_call([sys.executable, "-m", "venv", venv])
    subprocess.check_call([python, "-m", "pip", "install", "aiohttp", "telethon"])
    sys.exit(subprocess.call([python, os.path.abspath(__file__), *sys.argv[1:], "--lang", LANG]))


parser = argparse.ArgumentParser(
    description=T("Mini client Telegram via web per Windows Phone 8.1.",
                  "Tiny web Telegram client for Windows Phone 8.1."),
    epilog=T(HELP_IT, HELP_EN), formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("--lang", choices=("it", "en"), help="it / en")
parser.parse_args()

unset = [v for v in ("TG_API_ID", "TG_API_HASH", "WEB_PASSWORD") if not os.environ.get(v)]
if unset:
    sys.exit(T("Variabili mancanti: ", "Missing variables: ") + ", ".join(unset) + T(". Vedi", ". See") + ": python3 tgwp.py -h")
check_deps()

from aiohttp import web
from telethon import TelegramClient, utils

PASSWORD = os.environ["WEB_PASSWORD"]
CSRF = secrets.token_hex(16)
tg = None

CSS = """
@-ms-viewport{width:device-width}
body{margin:0;background:#000;color:#fff;font:17px 'Segoe WP','Segoe UI',sans-serif}
h1{font-weight:200;font-size:40px;margin:12px}
a{color:#fff;text-decoration:none}
.top{color:#1ba1e2;display:block;margin:12px 12px 0}
.chat{display:block;padding:10px 12px;word-wrap:break-word}
.chat small{display:block;color:#999;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.n{background:#1ba1e2;padding:0 7px;margin-left:6px}
.m{margin:6px 40px 6px 12px;padding:8px;background:#222;white-space:pre-wrap;word-wrap:break-word}
.out{margin:6px 12px 6px 40px;background:#1ba1e2}
.m small{display:block;opacity:.7;font-size:13px}
.m img{max-width:100%}
form{padding:12px}
textarea{box-sizing:border-box;width:100%;height:70px;font:inherit}
button{margin-top:8px;padding:8px 24px;background:#000;color:#fff;border:2px solid #fff;font:inherit}
"""

JS = """
function load(){var x=new XMLHttpRequest();
x.open('GET',location.pathname+'/msgs?t='+new Date().getTime());
x.onload=function(){var b=document.getElementById('msgs');
if(x.status==200&&x.responseText!=b.getAttribute('data-h')){
b.setAttribute('data-h',x.responseText);b.innerHTML=x.responseText;}};
x.send();}
setInterval(load,5000);
"""

e = html.escape


def page(title, body):
    return web.Response(content_type="text/html", text=(
        "<!DOCTYPE html><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>{e(title)}</title><style>{CSS}</style>{body}"))


@web.middleware
async def auth(request, handler):
    expected = "Basic " + base64.b64encode(f"wp:{PASSWORD}".encode()).decode()
    given = request.headers.get("Authorization", "")
    if not hmac.compare_digest(given.encode(), expected.encode()):
        return web.Response(status=401, headers={"WWW-Authenticate": 'Basic realm="tgwp"'})
    return await handler(request)


async def index(request):
    rows = []
    async for d in tg.iter_dialogs(limit=40):
        last = (d.message.message or T("[media]", "[media]")) if d.message else ""
        unread = f"<span class='n'>{d.unread_count}</span>" if d.unread_count else ""
        rows.append(f"<a class='chat' href='/c/{d.id}'>{e(d.name or T('Senza nome', 'No name'))}{unread}"
                    f"<small>{e(last[:80])}</small></a>")
    return page("Telegram", "<h1>chat</h1><a class='top' href='/'>" + T("aggiorna", "refresh") + "</a>" + "".join(rows))


async def render(chat):
    out = []
    for m in reversed(await tg.get_messages(chat, limit=30)):
        who = ""
        if not m.out:
            s = await m.get_sender()
            who = getattr(s, "first_name", None) or getattr(s, "title", "") or ""
        text = e(m.message or "")
        if m.photo:
            text = f"<img src='/p/{chat}/{m.id}' alt='{T('foto', 'photo')}'>\n" + text
        elif m.media and not text:
            text = T("[media non supportato]", "[unsupported media]")
        elif m.action:
            text = T("[evento]", "[event]")
        when = m.date.astimezone().strftime("%d/%m %H:%M")
        out.append(f"<div class='m{' out' if m.out else ''}'>"
                   f"<small>{e(who)} {when}</small>{text}</div>")
    return "".join(out)


async def chat_page(request):
    chat = int(request.match_info["chat"])
    title = utils.get_display_name(await tg.get_entity(chat)) or "chat"
    body = await render(chat)
    await tg.send_read_acknowledge(chat)
    return page(title, (
        f"<a class='top' href='/'>{T('tutte le chat', 'all chats')}</a><h1>{e(title)}</h1>"
        f"<div id='msgs'>{body}</div>"
        f"<form method='post' action='/c/{chat}'>"
        f"<input type='hidden' name='csrf' value='{CSRF}'>"
        f"<textarea name='text' placeholder='{T('Scrivi un messaggio', 'Write a message')}'></textarea>"
        f"<button>{T('Invia', 'Send')}</button></form><script>{JS}</script>"))


async def msgs(request):
    body = await render(int(request.match_info["chat"]))
    return web.Response(text=body, content_type="text/html")


async def send(request):
    chat = int(request.match_info["chat"])
    data = await request.post()
    if data.get("csrf") != CSRF:
        raise web.HTTPForbidden(text=T("Ricarica la pagina e riprova.", "Reload the page and try again."))
    if text := data.get("text", "").strip():
        await tg.send_message(chat, text, parse_mode=None)
    raise web.HTTPSeeOther(f"/c/{chat}")


async def photo(request):
    chat = int(request.match_info["chat"])
    m = await tg.get_messages(chat, ids=int(request.match_info["msg"]))
    if not m or not m.photo:
        raise web.HTTPNotFound()
    return web.Response(body=await m.download_media(file=bytes), content_type="image/jpeg")


async def main():
    global tg
    tg = TelegramClient("tgwp", int(os.environ["TG_API_ID"]), os.environ["TG_API_HASH"])
    await tg.start()  # al primo avvio chiede numero, codice e password qui nel terminale
    await tg.get_dialogs()
    app = web.Application(middlewares=[auth])
    app.add_routes([
        web.get("/", index),
        web.get(r"/c/{chat:-?\d+}", chat_page),
        web.post(r"/c/{chat:-?\d+}", send),
        web.get(r"/c/{chat:-?\d+}/msgs", msgs),
        web.get(r"/p/{chat:-?\d+}/{msg:\d+}", photo),
    ])
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", 8080).start()
    print(T("Pronto sulla porta 8080 (utente: wp)", "Ready on port 8080 (user: wp)"))
    await tg.run_until_disconnected()


if __name__ == "__main__":
    asyncio.run(main())
