import os
import stat


def load_token_file(path):
    """本人所有の通常ファイルだけを読み、値や外部例外を表示しない。"""
    descriptor = None
    try:
        descriptor = os.open(path,os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        info = os.fstat(descriptor)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or stat.S_IMODE(info.st_mode) not in (0o400,0o600)):
            raise ValueError("tokenファイルは本人所有の通常ファイル、権限0400または0600にしてください。")
        raw = os.read(descriptor,4097)
        if len(raw)>4096:
            raise ValueError("tokenファイルの形式が不正です。")
        value = raw.decode("ascii").strip("\r\n")
        if not value or any(ord(c)<33 or ord(c)>126 for c in value):
            raise ValueError("tokenファイルの形式が不正です。")
        return value
    except (OSError,UnicodeError):
        raise ValueError("tokenファイルを安全に読み取れません。存在・所有者・権限を確認してください。") from None
    finally:
        if descriptor is not None:
            os.close(descriptor)
