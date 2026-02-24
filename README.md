# Context Manager Serialization Fix

## 🔧 Summary
- Fixed `NameError: name 'func' is not defined` when serializing functions decorated with `@contextmanager`.
- Added safe unwrapping of decorated callables before serialization so we emit the original function definition instead of decorator-generated helpers that rely on missing closures.
- Added regression tests to cover context manager serialization and round-trip execution.

## 🧠 Root Cause
`contextlib.contextmanager` wraps your generator function in a helper that closes over a free variable named `func`. Our serializer was capturing that helper's source. When rehydrating the serialized payload, the closure (`func`) wasn’t present, causing a `NameError` at runtime.

## ✅ Fix Details
- Introduced a private helper `_unwrap` in `sqlmesh/utils/metaprogramming.py` that uses `inspect.unwrap` safely.
- `normalize_source` now unwraps callables before parsing/normalizing source so we capture the original, user-defined function (including decorators) rather than the wrapper.
- `serialize_env` now unwraps callables for name/file-path detection and payload generation, preventing helper-closure leakage into serialized code.
- Regression tests were added to `tests/utils/test_metaprogramming.py` to ensure `@contextmanager`-decorated functions serialize/prepare correctly and the decorator import is captured.

## 🧪 How to Run
```bash
# From repository root
python test_context_manager_serialization.py  # should print SUCCESS
```

Optionally run the targeted unit test (requires dev deps):
```bash
pytest basecode/tests/utils/test_metaprogramming.py -k contextmanager -q
```

> ⚠️ Full test suite may require optional extras (e.g., `agate`, `google-cloud`, `bs4`, etc.). For quick verification of this fix, use the scripts/commands above.

## 📁 Files Touched
- `basecode/sqlmesh/utils/metaprogramming.py`
  - Added `_unwrap` helper.
  - Unwrap callables in `normalize_source` and `serialize_env` before serialization.
- `basecode/tests/utils/test_metaprogramming.py`
  - Added `@contextmanager` helper and round-trip serialization test.
- `README.md` (this file)

## 🚀 Result
Functions using `@contextmanager` now serialize and execute correctly without `NameError`, and the regression is covered by tests.
