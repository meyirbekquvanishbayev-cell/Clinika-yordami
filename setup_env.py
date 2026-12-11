from pathlib import Path
from secrets import token_urlsafe
p=Path(__file__).with_name('.env')
if p.exists():
    print('.env already exists; unchanged')
else:
    text=Path(__file__).with_name('.env.example').read_text()
    for key in ('DJANGO_SECRET_KEY','POSTGRES_PASSWORD','BOT_SERVICE_TOKEN'):
        text=text.replace(key+'=\n',key+'='+token_urlsafe(32)+'\n')
    p.write_text(text); p.chmod(0o600); print('.env created')
