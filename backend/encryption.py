"""Credentials for optional, unattended Borg repository encryption."""
import hashlib
import os
from pathlib import Path
import secrets
import shlex


KEYS = Path('/var/lib/m45-drive-backuper/keys')


def key_path(repository):
    digest = hashlib.sha256(os.fsencode(repository)).hexdigest()
    return KEYS / (digest + '.passphrase')


def pending_path(repository):
    return key_path(repository).with_suffix('.pending')


def passcommand(repository):
    return '/usr/bin/cat ' + shlex.quote(str(key_path(repository)))


def borg_env(base, repository, encrypted):
    env = {key: value for key, value in base.items()
           if key not in ('BORG_PASSPHRASE', 'BORG_PASSCOMMAND', 'BORG_PASSPHRASE_FD')}
    if encrypted:
        env['BORG_PASSCOMMAND'] = passcommand(repository)
    else:
        env['BORG_PASSPHRASE'] = ''  # Never prompt on a background or GUI protocol.
    return env


def create_key(repository, atomic):
    """Keep a generated passphrase on the host; return it for one-time display."""
    if KEYS.is_symlink():
        raise ValueError('The backup credential directory must not be a link.')
    KEYS.mkdir(mode=0o700, parents=True, exist_ok=True)
    KEYS.chmod(0o700)
    if KEYS.stat().st_uid != os.geteuid():
        raise ValueError('The backup credential directory must be owned by the backup service.')
    path = key_path(repository)
    pending = pending_path(repository)
    if path.exists() or path.is_symlink():
        if (pending.is_file() and not path.is_symlink() and path.stat().st_uid == os.geteuid()
                and path.stat().st_mode & 0o777 == 0o600):
            return path.read_text().strip()
        raise ValueError('A credential already exists for this folder. The repository was not changed.')
    passphrase = secrets.token_urlsafe(48)
    atomic(pending, '\n', 0o600)
    atomic(path, passphrase + '\n', 0o600)
    return passphrase
