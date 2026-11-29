from __future__ import annotations

import os
from functools import lru_cache

from hoard import api
from hoard.contract import Context

from kobold import KIND


def path_in(ctx) -> str:
    return os.path.join(ctx.data, f"{KIND.name}.sqlite")


@lru_cache(maxsize=1)
def reader(data: str):
    return api.open_database(KIND, Context(data=data, cache=""))


def rows(ctx, query: str, parameters: tuple = ()) -> list:
    if not os.path.exists(path_in(ctx)):
        return []
    return reader(ctx.data).execute(query, parameters).fetchall()
