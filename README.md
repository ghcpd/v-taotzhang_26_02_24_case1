# Fix for Context Manager Serialization Issue

## Problem
When Python models used functions decorated with `@contextmanager`, the environment serialization process would throw a `NameError: name 'func' is not defined`. This completely prevented loading models that relied on context manager utilities.

## Root Cause
The issue occurred because:

1. When the `@contextmanager` decorator is applied to a function, it wraps the function with a wrapper that implements the context manager protocol
2. This wrapper function has internal variable references (like `func`) that belong to the `contextlib` module's scope
3. When the `getsource()` function tried to extract the source code of the decorated function, it was working with the wrapper object's code object
4. The wrapper's bytecode had references to internal contextlib variables that don't exist in the serialized environment
5. During `prepare_env`, when the serialized code was executed, these unresolved references caused a `NameError`

## Solution
The fix uses Python's `inspect.unwrap()` function to get the original, undecorated function before extracting its source code.

### Changes Made
Modified the `getsource()` function in `sqlmesh/utils/metaprogramming.py`:

**Before:**
```python
def getsource(obj: t.Any) -> str:
    """Get the source of a function or class..."""
    path = inspect.getsourcefile(obj)
    ...
    elif inspect.isfunction(obj):
        obj = obj.__code__  # Working with potentially wrapped function
```

**After:**
```python
def getsource(obj: t.Any) -> str:
    """Get the source of a function or class..."""
    # Unwrap decorated functions (e.g., @contextmanager, @wraps) to get the actual source
    # This prevents issues with wrapper functions that have internal variable references
    unwrapped_obj = inspect.unwrap(obj)
    path = inspect.getsourcefile(unwrapped_obj)
    ...
    elif inspect.isfunction(unwrapped_obj):
        code_obj = unwrapped_obj.__code__  # Working with original function
```

## How It Works
- `inspect.unwrap()` recursively follows `__wrapped__` attributes to get to the original function
- By using the unwrapped function to find the source file and line number, we bypass wrapper-related issues
- When reading the source lines from the file, we still get the complete decorated function definition (decorators are included in the source file)
- The decorators are preserved in the serialized environment because they're part of the source code read from the file
- This allows decorated functions to be properly serialized without including wrapper internals

## Impact
- Functions decorated with `@contextmanager` (and other decorators using `functools.wraps`) now serialize correctly
- The serialized code can be executed without `NameError` for internal wrapper variables
- Decorators are properly preserved in the serialized output
- This fix applies broadly to any decorator implemented via `functools.wraps`

## Testing
The included test script `test_context_manager_serialization.py` validates that:
1. A context manager function can be captured in a build environment
2. The environment can be serialized successfully
3. The serialized environment can be deserialized and executed
4. The context manager works correctly after deserialization
