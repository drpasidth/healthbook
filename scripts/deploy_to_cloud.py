#!/usr/bin/env python3
"""Deploy Healthbook -> root@178.128.92.242:/var/www/healthbook"""
from __future__ import annotations

import os
import secrets
import sys
import tarfile
import time
from pathlib import Path

import paramiko
from scp import SCPClient

HOST = os.environ.get('DEPLOY_SSH_HOST', '178.128.92.242')
USER = os.environ.get('DEPLOY_SSH_USER', 'root')
PASSWORD = os.environ.get('DEPLOY_PASSWORD', '')
REMOTE = '/var/www/healthbook'
LOCAL = Path(__file__).resolve().parent.parent
SERVICE = 'gunicorn-healthbook.service'
PORT = int(os.environ.get('HEALTHBOOK_PORT', '8130'))
PYTHON = os.environ.get('DEPLOY_PYTHON', 'python3.10')

SKIP_DIR_NAMES = {
    '.git', '.venv', 'venv', '__pycache__', 'staticfiles', 'node_modules',
    '.idea', '.vscode', 'scripts',
}
SKIP_SUFFIXES = {'.pyc', '.pyo', '.log'}
SKIP_FILE_NAMES = {'.DS_Store', 'Thumbs.db', 'db.sqlite3', '.env'}
SKIP_REL_PATHS = set()


def should_skip(path: Path, root: Path) -> bool:
    try:
        rel = path.relative_to(root)
    except ValueError:
        return True
    if rel.as_posix() in SKIP_REL_PATHS:
        return True
    if set(rel.parts) & SKIP_DIR_NAMES:
        return True
    if path.is_file():
        if path.name in SKIP_FILE_NAMES:
            return True
        if path.suffix.lower() in SKIP_SUFFIXES:
            return True
        if path.stat().st_size > 50 * 1024 * 1024:
            return True
    return False


def build_tar(local_root: Path) -> Path:
    out = Path(__file__).resolve().parent / '_healthbook_deploy.tar.gz'
    count = 0
    print(f'Creating archive {out} ...')
    with tarfile.open(out, 'w:gz') as tar:
        for path in local_root.rglob('*'):
            if should_skip(path, local_root):
                continue
            if path.is_dir():
                continue
            tar.add(str(path), arcname=path.relative_to(local_root).as_posix())
            count += 1
    print(f'Archive ready: {count} files, {out.stat().st_size / (1024 * 1024):.1f} MB')
    return out


def run(ssh, cmd, timeout=600):
    print(f'\n$ {cmd[:200]}{"..." if len(cmd) > 200 else ""}')
    _, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    code = stdout.channel.recv_exit_status()
    out = stdout.read().decode('utf-8', 'replace')
    err = stderr.read().decode('utf-8', 'replace')
    if out.strip():
        try:
            print(out[-5000:])
        except UnicodeEncodeError:
            print(out[-5000:].encode('ascii', 'replace').decode('ascii'))
    if err.strip():
        try:
            print('[stderr]', err[-2000:])
        except UnicodeEncodeError:
            print('[stderr]', err[-2000:].encode('ascii', 'replace').decode('ascii'))
    print('[exit]', code)
    return code, out, err


def main() -> int:
    if not PASSWORD:
        print('Set DEPLOY_PASSWORD environment variable', file=sys.stderr)
        return 1
    if not (LOCAL / 'manage.py').exists():
        print(f'missing manage.py under {LOCAL}', file=sys.stderr)
        return 1

    secret = secrets.token_urlsafe(48)
    archive = build_tar(LOCAL)

    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    print(f'Connecting to {HOST}...')
    ssh.connect(HOST, username=USER, password=PASSWORD, timeout=60)

    remote_tar = '/tmp/healthbook_deploy.tar.gz'
    with SCPClient(ssh.get_transport(), socket_timeout=600) as scp:
        scp.put(str(archive), remote_tar)

    env_content = f"""DJANGO_SECRET_KEY={secret}
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=178.128.92.242,localhost,127.0.0.1,.biz-flow.org,.production-flow.org
DJANGO_TIME_ZONE=Asia/Bangkok
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini
"""
    service_content = f"""[Unit]
Description=Healthbook Django Application
After=network.target

[Service]
Type=simple
User=www-data
Group=www-data
WorkingDirectory={REMOTE}
EnvironmentFile=-{REMOTE}/.env
Environment=PATH={REMOTE}/venv/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/bin
ExecStart={REMOTE}/venv/bin/python -m gunicorn --workers 3 --bind 0.0.0.0:{PORT} --timeout 60 config.wsgi:application
ExecReload=/bin/kill -s HUP $MAINPID
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
"""

    sftp = ssh.open_sftp()
    with sftp.file('/tmp/healthbook.env', 'w') as f:
        f.write(env_content)
    with sftp.file('/tmp/gunicorn-healthbook.service', 'w') as f:
        f.write(service_content)
    sftp.close()

    cmds = [
        f'mkdir -p {REMOTE}',
        f'cd {REMOTE} && tar xzf {remote_tar}',
        f'rm -f {remote_tar}',
        f'test -f {REMOTE}/.env || cp /tmp/healthbook.env {REMOTE}/.env',
        f'rm -f /tmp/healthbook.env',
        f'if [ -x {REMOTE}/venv/bin/python ]; then {REMOTE}/venv/bin/python -c "import sys; raise SystemExit(0 if sys.version_info[:2]>=(3,10) else 1)" 2>/dev/null || rm -rf {REMOTE}/venv; fi',
        f'{PYTHON} -m venv {REMOTE}/venv 2>/dev/null || true',
        f'{REMOTE}/venv/bin/pip install -U pip wheel',
        f'{REMOTE}/venv/bin/pip install -r {REMOTE}/requirements.txt',
        f'cd {REMOTE} && {REMOTE}/venv/bin/python manage.py migrate --noinput',
        f'cd {REMOTE} && {REMOTE}/venv/bin/python manage.py collectstatic --noinput',
        f'cd {REMOTE} && {REMOTE}/venv/bin/python manage.py seed_thai_foods',
        f'chown -R www-data:www-data {REMOTE}',
        f'cp /tmp/gunicorn-healthbook.service /etc/systemd/system/{SERVICE}',
        f'rm -f /tmp/gunicorn-healthbook.service',
        'systemctl daemon-reload',
        f'systemctl enable {SERVICE}',
        f'systemctl restart {SERVICE}',
        f'sleep 2 && systemctl is-active {SERVICE}',
        f'curl -s -o /dev/null -w "%{{http_code}}" http://127.0.0.1:{PORT}/',
    ]
    for c in cmds:
        code, _, _ = run(ssh, c, timeout=900)
        if code != 0 and 'seed_thai_foods' not in c:
            print('FAILED:', c)
            ssh.close()
            return code

    ssh.close()
    archive.unlink(missing_ok=True)
    print(f'\nDONE — Healthbook deployed at http://{HOST}:{PORT}/')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
