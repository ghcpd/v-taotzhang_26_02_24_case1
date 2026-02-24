"""
Test script to verify that functions using context manager decorators 
can be properly serialized and prepared.

This test validates that the metaprogramming utilities correctly handle
callable objects that may raise TypeError when inspecting their file paths.

Required dependencies: pip install astor pydantic
"""
import sys
import types
import traceback
from pathlib import Path
from contextlib import contextmanager

# Setup minimal mocks to avoid loading the entire sqlmesh package
basecode_path = Path(__file__).parent / "basecode"

# Create mock modules to satisfy imports in metaprogramming.py
def create_mock_module(name):
    mod = types.ModuleType(name)
    sys.modules[name] = mod
    return mod

# Mock sqlmesh.core.constants
constants_mod = create_mock_module("sqlmesh.core.constants")
constants_mod.SQLMESH_METADATA = "__sqlmesh_metadata__"
constants_mod.SQLMESH_MACRO = "__sqlmesh_macro__"

# Mock sqlmesh.utils with helper functions
utils_mod = create_mock_module("sqlmesh.utils")

def format_exception(e):
    return traceback.format_exception(type(e), e, e.__traceback__)

def unique(items):
    seen = set()
    result = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result

utils_mod.format_exception = format_exception
utils_mod.unique = unique

# Mock sqlmesh.utils.errors
errors_mod = create_mock_module("sqlmesh.utils.errors")
class SQLMeshError(Exception):
    pass
errors_mod.SQLMeshError = SQLMeshError

# Mock sqlmesh.utils.pydantic
from pydantic import BaseModel, ConfigDict
pydantic_mod = create_mock_module("sqlmesh.utils.pydantic")

class PydanticModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

pydantic_mod.PydanticModel = PydanticModel

# Create parent modules
create_mock_module("sqlmesh")
create_mock_module("sqlmesh.core")

# Now load metaprogramming module directly
import importlib.util
spec = importlib.util.spec_from_file_location(
    "sqlmesh.utils.metaprogramming",
    basecode_path / "sqlmesh" / "utils" / "metaprogramming.py"
)
metaprogramming = importlib.util.module_from_spec(spec)
sys.modules["sqlmesh.utils.metaprogramming"] = metaprogramming
spec.loader.exec_module(metaprogramming)

build_env = metaprogramming.build_env
serialize_env = metaprogramming.serialize_env
prepare_env = metaprogramming.prepare_env


@contextmanager
def test_context_manager():
    """A simple context manager for testing."""
    yield "test_value"


def main_function_using_context_manager():
    """A function that uses the context manager - this is what we want to serialize."""
    with test_context_manager() as value:
        result = value
    return result


def test_serialize_function_with_context_manager():
    """
    Test that we can serialize and prepare a function that uses a context manager.
    
    This tests that the serialization process correctly handles decorated functions
    like those created with @contextmanager, which may have complex internal wrappers.
    """
    env = {}
    path = Path(__file__).parent
    
    # Build the environment for the function
    build_env(
        main_function_using_context_manager,
        env=env,
        name="main_function_using_context_manager",
        path=path,
    )
    
    # Serialize the environment
    serialized = serialize_env(env, path=path)
    # The contextmanager decorator itself should also be included in the
    # serialized environment (as an import) so that the decorated generator can
    # be re-created when preparing.
    assert "contextmanager" in serialized, "Decorator 'contextmanager' must be captured"

    # dump debug info to file since terminal output may be truncated
    with open(path / 'debug_serialized.txt', 'w', encoding='utf8') as f:
        f.write('KEYS: ' + ','.join(serialized.keys()) + '\n')
        for k, v in serialized.items():
            f.write(f"ITEM {k} kind={v.kind} name={v.name}\n")
            f.write(v.payload + '\n---\n')
    
    # Prepare (execute) the serialized environment
    # This should not raise any NameError or other exceptions
    prepared_env = prepare_env(serialized)
    
    # Verify the function exists in the prepared environment
    assert "main_function_using_context_manager" in prepared_env, \
        "Function should be in prepared environment"
    
    # Verify the function can be called
    func = prepared_env["main_function_using_context_manager"]
    result = func()
    assert result == "test_value", f"Expected 'test_value', got '{result}'"
    
    print("SUCCESS: Function with context manager serialized and executed correctly!")
    return True


def main():
    """Run the test."""
    try:
        test_serialize_function_with_context_manager()
        sys.exit(0)
    except TypeError as e:
        print(f"FAILED: TypeError during serialization - {e}")
        print("This indicates an issue with handling decorated functions in serialize_env.")
        sys.exit(1)
    except NameError as e:
        print(f"FAILED: NameError during prepare_env - {e}")
        print("This indicates that required imports were not properly captured.")
        sys.exit(1)
    except Exception as e:
        print(f"FAILED: Unexpected error - {type(e).__name__}: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
