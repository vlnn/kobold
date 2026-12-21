from __future__ import annotations

import os
from typing import NamedTuple

from kobold.folders import NOOK, is_nook, is_vault_folder
from kobold.timing import timed_call

ROOT_SETTING = "KOBOLD_ROOT"
SOURCES_SETTING = "KOBOLD_SOURCES"
INBOXES_SETTING = "KOBOLD_INBOXES"
NEW_NOOK = "Nook"


def device_of(ctx, setting: str) -> str:
    value = ctx.setting(setting).strip()
    return os.path.expanduser(value) if value else ""


def device_root(ctx) -> str:
    nooks = ctx.roots_of(NOOK)
    return os.path.dirname(nooks[0]) if nooks else ""


def ground(ctx) -> list:
    root = device_root(ctx)
    return [root] if root else []


@timed_call("scandir")
def top_folders(device: str) -> list:
    return sorted(entry.name for entry in os.scandir(device) if entry.is_dir())


class nook_of(NamedTuple):
    setting: str

    def __call__(self, ctx) -> list:
        device = device_of(ctx, self.setting)
        if not device:
            return []
        found = next((name for name in top_folders(device) if is_nook(name)), NEW_NOOK) if os.path.isdir(device) else NEW_NOOK
        return [os.path.join(device, found)]


class vault_of(NamedTuple):
    setting: str

    def __call__(self, ctx) -> list:
        device = device_of(ctx, self.setting)
        if not device:
            return []
        if not os.path.isdir(device):
            return [device]
        return [os.path.join(device, name) for name in top_folders(device) if is_vault_folder(name)]


def folders_in(value: str) -> list:
    named = (os.path.normpath(os.path.expanduser(part.strip())) for part in value.split(":") if part.strip())
    return list(dict.fromkeys(named))


def is_inside(path: str, folder: str) -> bool:
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def library_home(ctx, setting: str) -> str:
    return next(iter(folders_in(ctx.setting(setting))), "")


class inboxes_of(NamedTuple):
    library: str
    setting: str

    def __call__(self, ctx) -> list:
        home = library_home(ctx, self.library)
        return [folder for folder in folders_in(ctx.setting(self.setting)) if folder != home] if home else []


class library_of(NamedTuple):
    setting: str
    inboxes: str

    def __call__(self, ctx) -> list:
        home = library_home(ctx, self.setting)
        apart = [folder for folder in inboxes_of(self.setting, self.inboxes)(ctx) if not is_inside(folder, home)]
        return [home, *apart] if home else []


def parent_is_dir(root: str) -> bool:
    return os.path.isdir(os.path.dirname(root))
