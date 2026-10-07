"""Keep validated contract collections stable after a frozen Pydantic model is created.

Pydantic's frozen=True protects field assignment, but leaves list/dict contents mutable.
These subclasses preserve normal JSON array/object serialization and list/dict equality.
"""
from __future__ import annotations

import copy
from typing import Any

from pydantic import BaseModel


def _blocked(*_args: Any, **_kwargs: Any) -> None:
    raise TypeError("validated contract collections are immutable; create a new revision")


class FrozenList(list):
    __setitem__ = __delitem__ = append = clear = extend = insert = pop = remove = reverse = sort = _blocked
    __iadd__ = __imul__ = _blocked

    def __copy__(self):
        return FrozenList(self)

    def __deepcopy__(self, memo):
        result = FrozenList(copy.deepcopy(list(self), memo))
        memo[id(self)] = result
        return result


class FrozenDict(dict):
    __setitem__ = __delitem__ = clear = pop = popitem = setdefault = update = _blocked
    __ior__ = _blocked

    def __copy__(self):
        return FrozenDict(self)

    def __deepcopy__(self, memo):
        result = FrozenDict(copy.deepcopy(dict(self), memo))
        memo[id(self)] = result
        return result


def freeze(value: Any) -> Any:
    if isinstance(value, BaseModel):
        for name in value.__class__.model_fields:
            object.__setattr__(value, name, freeze(getattr(value, name)))
        return value
    if isinstance(value, list) and not isinstance(value, FrozenList):
        return FrozenList(freeze(item) for item in value)
    if isinstance(value, dict) and not isinstance(value, FrozenDict):
        return FrozenDict({key: freeze(item) for key, item in value.items()})
    if isinstance(value, tuple):
        return tuple(freeze(item) for item in value)
    return value
