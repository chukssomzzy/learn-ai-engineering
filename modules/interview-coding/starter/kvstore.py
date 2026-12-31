"""Task 5: the AI-assisted round -- find and fix the assistant's bugs.

Canva's engineering blog describes an interview round built around exactly this: a realistic,
ambiguous problem, solved with an AI assistant, where you're graded on finding and fixing the
assistant's mistakes -- not on typing the code yourself. A transactional key-value store (begin,
commit, abort) is the genre OpenAI and xAI are reported to ask.

Below is what an assistant wrote for "a transactional key-value store, with nested transactions".
It reads cleanly, and a shallow test (set a key, commit, read it back) passes. It has three
subtle bugs, each one only visible once transactions nest. Don't edit this file: `course start`
copies it to work/interview-coding/kvstore.py, which is yours to fix. This copy, the one you were
given, stays here so the check can prove your tests catch its bugs.
"""


class KVStore:
    """A key-value store with nested transactions. begin() opens one (nested inside whatever is
    already open); commit() applies the innermost open transaction into the one around it (or
    into the store itself, if it was the outermost); abort() discards the innermost one, as if it
    never happened. in_transaction() says whether one is open at all."""

    _DELETED = object()

    def __init__(self):
        self._base = {}
        self._stack = []  # one dict per open transaction, innermost last

    def begin(self) -> None:
        self._stack.append({})

    def commit(self) -> None:
        if not self._stack:
            raise RuntimeError("commit() with no open transaction")
        closing = self._stack.pop()
        if self._stack:
            self._stack[-1].update(closing)
            return
        for key, value in closing.items():
            if value is self._DELETED:
                self._base.pop(key, None)
            else:
                self._base[key] = value

    def abort(self) -> None:
        if not self._stack:
            raise RuntimeError("abort() with no open transaction")
        self._stack[-1].clear()

    def in_transaction(self) -> bool:
        return bool(self._stack)

    def get(self, key, default=None):
        for layer in self._stack:
            if key in layer:
                value = layer[key]
                return default if value is self._DELETED else value
        return self._base.get(key, default)

    def set(self, key, value) -> None:
        if self._stack:
            self._stack[0][key] = value
        else:
            self._base[key] = value

    def delete(self, key) -> None:
        if self._stack:
            self._stack[-1][key] = self._DELETED
        else:
            self._base.pop(key, None)
