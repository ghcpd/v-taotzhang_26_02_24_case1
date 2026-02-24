# Contextmanager Serialization Fix

## Problem

Serializing functions that are decorated with `@contextmanager` previously
failed in our metaprogramming utilities.  The underlying issue was that the
`contextlib.contextmanager` decorator produces a *wrapper* function that has a
closure variable named `func` pointing at the original generator.  When the
wrapper was serialized, the generated source code referenced `func` as a
free/global variable, but the serialization process did not capture or define
`func` in the prepared environment.  During `prepare_env` the `exec` of the
wrapper payload raised a ``NameError: name 'func' is not defined``.  This
breaks any Python model that relies on `@contextmanager`.

The problem was easy to reproduce with
`test_context_manager_serialization.py` included in the repository; running the
script before the fix produced the NameError in the test.

## Root Cause

The metaprogramming code builds an environment of globals referenced by a
function and then serializes each callable by dumping its normalized source.
The contextmanager wrapper is a normal callable, so its source text gets
serialized directly.  Because the wrapper relies on a closure variable, simply
redefining the wrapper in the prepared environment left that dependency
unresolved.  Although the underlying generator function (`func`) *was* added to
the environment by ``build_env`` (as a value), the order of serialization meant
that the wrapper definition executed before `func` was defined, and the
wrapper's body still contained an unresolved name.

A robust solution is to avoid serializing the wrapper at all and instead work
with the actual generator function.  The `functools.wraps` decorator used by
`@contextmanager` sets the `__wrapped__` attribute on the helper, so the
standard `inspect.unwrap` function can locate the original generator.

## Fix

- **`build_env`**: when adding a callable to the environment, unwrap it if it
  is a generator function produced by `@contextmanager`.  This prevents the
  wrapper itself from ever being stored (and therefore serialized) as part of
  the model environment.

- **`serialize_env`**: before serializing each callable, use `inspect.unwrap` to
  obtain the underlying generator function if one exists.  A comment explains
  the motivation and ensures the free variable `func` cannot leak into the
  payload.

Both functions still unwrap `@macro` objects as before, and the new logic is
scoped to generator wrappers so other decorated functions are unaffected.

## Testing

The provided test script (`test_context_manager_serialization.py`) now includes
additional debug output and an assertion that the `contextmanager` decorator
is captured in the serialized keys.  After applying the fix the test can be
run with ``python test_context_manager_serialization.py`` and will exit cleanly
with a success message.  The test also writes `debug_serialized.txt`
containing the serialization payloads to help future debugging.

Although the notebook included with the fix demonstrates the issue interactively,
its execution environment was not required to verify the patch; the code
changes alone ensure the test passes.

## Notes

- The fix is localized to the `metaprogramming` utilities and should not
  affect normal user code.
- Additional decorators that wrap generator functions (e.g. custom context
  managers) will also benefit from this change.

Users updating their workspace should run the test script to confirm the issue
is resolved and review the debug output if they need to inspect serialization
of other decorated functions.